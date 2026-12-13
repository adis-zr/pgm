"""Field accounting for the hidden-cut experiment. Adapted from the pinned
DENSE-QUERY-2, DENSE-QUERY-1 and DS1 fieldcost.py. Pure receipt arithmetic. See COST.md for the distinction
between paid phases, bounded prefixes, planning prices and offline work.
"""
from fractions import Fraction as F
from math import ceil
import json

CLOCK = (256, 512, 1024, 2048, 4096, 8192, 16384, 32768, 49152, 65536,
         81920, 98304, 114688, 131072, 196608, 262144)
GRID, Q, COEF = 1 << 40, 1 << 30, 1 << 22
VERTICES, NEIGHBORS = 165, 1137


def _ceildiv(a, b):
    return (a + b - 1) // b


def _stats(stats, key):
    stats = stats or {}
    for s in (stats, stats.get("model_stats"), stats.get("field_stats")):
        if isinstance(s, dict) and s.get(key) is not None:
            return s[key]


def _radius(a, eta, ell, M):
    """Waterfall in the maximum over all labels. Units of probability."""
    penalty = F(ell) / eta
    maxima = {}
    for rows, shifts in zip(a["reciprocal_sum_ticks"], a["padding_ticks"], strict=True):
        lo, hi = [], []
        for (t, u), width in zip(rows, shifts, strict=True):
            c = F(1, 4) + F(width, COEF)
            l = (M-penalty)*Q/t - c
            r = 1+c - (M-penalty)*Q/u
            lo.append(max(0, (l*GRID).__floor__()))
            hi.append(min(GRID, ceil(r*GRID)))
            for key, v in (("proxy_at_M", (1+2*c)*penalty/(2*M)),
                           ("reciprocal", (r-l)/2),
                           ("outward_grid", F(ceil(r*GRID)-(l*GRID).__floor__(), 2*GRID)),
                           ("clipped", F(hi[-1]-lo[-1], 2*GRID))):
                maxima[key] = max(maxima.get(key, v), v)
        for x, y in zip(lo, hi, strict=True):
            d = min(y, GRID-sum(lo)+x)-max(x, GRID-sum(hi)+y)
            maxima["simplex"] = max(maxima.get("simplex", F(0)), F(d, 2*GRID))
    maxima["normalized"] = F(a["radius_ticks"], GRID)
    return {name: str(value) for name, value in maxima.items()}


def _native(n, k, u, M):
    """Exact full-batch work, except explicit bounds, for this panel only."""
    h = 8*n
    W = u+h*M
    weights = W+n*M
    return dict(updates=W, burn_batches=_ceildiv(u, 60000), sample_batches=M//128,
                weights_calls=weights, burn_products=4*n*u,
                stride_products=4*n*h*M, snapshot_products=4*n*n*M,
                correction_products=16*k*n*M, draw_products=2*W,
                guard_products_bounds=[W, 3*W], guard_abs_bounds=[W, 3*W],
                step_add_sub_bounds=[4*W, 9*W],
                denominator_tests=8*k*M, real_cell_draws=W,
                observation_add_sub=(3*n+20*k*n+28*k)*M,
                observation_div=(4*n+8*k)*M, integer_tick_add=16*k*M,
                word_to_real=W, real_to_uint64=8*k*M,
                weight_double_read_bytes=32*(1+n)*weights,
                correction_dot_double_read_bytes=256*k*n*M,
                label_state_read_bytes=4*n*(weights+4*k*M))


def _prefix(n, k, a, d):
    """Batch counters commit only on native return. Word counter survives native failure."""
    w, U = d['words'], d['U']
    why = str(a.get('reason') or '')
    if w is None:
        # A killed trajectory can end at the last durable look. The suffix
        # is censored even when the recorded prefix has an exact price.
        if 'burn_completed' in a and 'native_build' in a:
            u, m = a['burn_completed'], a.get('observations',0)
            low = 4*n*u + d['per_snapshot_core']*m
            d.update(native_state='no terminal word counter',core_lower=low,
                     committed_core=low, acknowledged_updates=u+8*n*m,acknowledged_observations=m)
            return
        if ('margin_m' not in a or why == 'joint field native setup' or
                why == 'no positive confidence numerator within reporting clock' or
                why.startswith('field_native_')):
            d.update(native_state='pre-chain refusal', core=0, core_lower=0, core_upper=0,
                     observations=0, updates=0, words=0, rejected_words=0, refills=0,
                     refill_bytes=0)
        else:
            d.update(native_state='unknown', core_lower=0)
        return
    u, M = d['U_done'] or 0, d['M'] or 0
    h, S = 8*n, d['per_snapshot_core']
    p = u + h*M
    codes = 2048 % n
    # Successful batches can have at most 63 rejected words per accepted word.
    # Deadline polls are outside the calls. A failed native batch may have
    # consumed a partial trajectory even if no rejection occurred.
    failed_batch = a.get('poisoned') or why in {'field_rounding_or_failed_batch', 'field_entropy_failure',
        'ambiguous_field_transition', 'field_denominator_refusal', 'field_site_rejection_limit',
        'field_observation_limit', 'field_native_failure'} or a.get('refusal_kind') == 'MEMORY'
    low = 4*n*u + S*M
    full = _native(n, k, u, M)
    rf = _ceildiv(w, 8192)
    d.update(refills=rf, refill_bytes=65536*rf, rejected_site_codes=codes,
             short_read_extra_upper=65535 if why == 'field_entropy_failure' else 0,
             full_refill_syscall_bounds=[rf, 512*rf], core_lower=low,
             acknowledged_updates=p, acknowledged_observations=M, committed_core=low,
             site_code_tests=w, accepted_codes=2048-codes,unused_fetched_words=8192*rf-w)
    d['phases'].append(dict(phase='trajectory', tag='derived for acknowledged batches', work=full))
    if (U is None or not 0 <= u <= U or M < 0 or M % 128 or M > CLOCK[-1] or
            (M and u != U) or (u != U and u % 60000) or w < p or
            sum(full[t+'_products'] for t in ('burn','stride','snapshot','correction')) != low):
        d['discrepancies'].append('committed trajectory counters')
        return
    if failed_batch and w > p:
        # A burn call has no snapshot. A sample call holds at most 128.
        residual = min(w-p, min(60000, U-u) if u < U else 128*h)
        extra_obs = 0 if u < U else min(CLOCK[-1]-M, residual//h)
        d.update(native_state='unresolved batch',
                 core_upper=low+4*n*residual+(4*n*n+16*k*n)*extra_obs,
                 extra_weight_evaluations_upper=residual+n*extra_obs,
                 extra_observations_touched_upper=extra_obs,
                 extra_divisions_upper=(4*n+8*k)*extra_obs,extra_guard_products_upper=3*residual,
                 extra_draw_products_upper=2*residual,
                 rejected_words_bounds=[max(0, w-p-residual), w-p] if codes else [0,0])
        # Ambiguity happens after the failing step's full weight vector,
        # before state change. With no site rejection the suffix is known.
        if not codes and why == 'ambiguous_field_transition':
            if residual != w-p or residual<1:
                d['discrepancies'].append('failed update batch')
                return
            extra = 0 if u<U else (residual-1)//h
            performed = low+4*n*residual+(4*n*n+16*k*n)*extra
            d.update(native_state='failed step reconstructed', core_lower=performed,
                     core_upper=performed, rejected_words=0,
                     performed_exact=dict(weights_evaluated=w+n*(M+extra), failed_steps=1,
                         steps_completed=w-1, observations=M+extra,
                         observation_divisions=(4*n+8*k)*(M+extra), draw_products=2*w,
                         guard_products_bounds=[w,3*w],core_products=performed))
    else:
        d.update(native_state='whole batches', updates=p, observations=M,
                 rejected_words=w-p, unused_fetched_words=8192*rf-w,
                 core_upper=low, core=low, burn_share=float(F(4*n*u,low)) if low else None,
                 opening_ratio=float(F(low,d['nominal_open_products'])))
        if w > (64 if codes else 1)*p or ('updates' in a and a['updates'] != p):
            d['discrepancies'].append('entropy or update identity')
    if a.get('status') in ('CERTIFIED','STATISTIC') and (a.get('updates') != p or u != U or
            M not in CLOCK or failed_batch or a.get('stride') != h):
        d['discrepancies'].append('terminal trajectory')
    if a.get('reciprocal_sum_ticks') and a.get('radius_ticks') is not None and M and d['eta'] and F(d['eta'])*M>d['ell']:
        d['radius_waterfall'] = _radius(a, F(d['eta']), d['ell'], M)
    if not failed_batch and d['core'] is not None and a.get('status') not in ('CERTIFIED','STATISTIC'):
        future = next((v for v in CLOCK if v > M), None)
        d['additional_to_next_look_if_uninterrupted'] = (
            None if future is None else 4*n*(U-u)+S*(future-M))


def attempt(n, k, present, index, a, stats):
    e, D = n*(n-1)//2, 4*n
    V, f = 4*n+16*present, n+present
    S = 36*n*n+16*n*k
    B, ell = a.get("B"), a.get("ell")
    r = a.get("reason")
    proof, sw = a.get("proof") or {}, a.get("spectral_work") or {}
    m = F(a["margin_m"]) if a.get("margin_m") is not None else None
    widths = a.get("padding_ticks")
    support = F(max(map(max, widths)), COEF) if widths else None
    solves = sw.get("eigensolves")
    branch = {1: "single", 24: "refined"}.get(solves)
    checked = m is not None or r == "no positive gap"
    reached_fit = checked or r in ("Gram fit failure", "proposal range", "Gram range", "Gram residual range")
    if solves is None and checked and D > 320:
        solves, branch = 1, "single (dimension)"
    elif solves is None and checked:
        branch = "one or 24"
    max_solves = 1 if D > 320 else 24
    early = r in ("local penalties alone", "non-weak edge", "centered table range", "row width range", "log range", "ambiguous log tick") or B is None
    if early:
        branch, solves = "before fit", 0
    phases = []
    d = dict(index=index, status=a.get("status"), reason=r,
             attribution="retained record",
             branch=branch, solves=solves, B=B, ell=ell, margin=str(m) if m is not None else None,
             support=str(support) if support is not None else None, eta=None,
             M=a.get("observations"), U=a.get("burn"), U_done=a.get("burn_completed"),
             words=a.get("random_uint64_consumed"), core=None, core_lower=None, core_upper=None,
             proxy=None, M_star=None, core_star=None, burn_share=None, phases=phases, looks=[],
             nominal_open_products=256*S, per_snapshot_core=S, discrepancies=[],
             measured_s=dict(inclusive=a.get("total_inside_s"), breakdown=a.get("phase_seconds"),
                             spectral_subset={z: sw.get(z) for z in ("row_build_s", "fit_s", "check_s")}))
    times = a.get("phase_seconds")
    if times and a.get("total_inside_s") is not None and "gap_and_setup" in times:
        d["measured_s"]["other_inside"] = a["total_inside_s"] - sum(times.values())
        if all(z is not None for z in d["measured_s"]["spectral_subset"].values()):
            d["measured_s"]["gap_and_setup_remainder"] = (
                times["gap_and_setup"] - sum(d["measured_s"]["spectral_subset"].values()))
    # Conditional full-path inventories, separate from any prefix claim.
    def stage(name, completed, **full):
        phases.append(dict(phase=name, tag=("derived" if completed else "prefix bounded 0..full"),
                           full_path=full))
    stage("fold_and_slopes", B is not None, factors=f, entries=V, bit_checks=2*V,
          factor_range_multiplications=f, rational_operand_bits=stats.get("operand_bits"),
          binary64_pair_tensor_bytes=128*n*n,
          rational_min_max_comparisons=3*(V-f), rational_ratios=V+f,
          rational_to_binary64=V, log64=k*(16*n+4), exp64=4*k,
          div64=(4*n+4)*k, mul64=48*n*k, rint64=16*n*k, support_ranges=4*n*k,
          hash_tensor_bytes=64*n*k, array_bytes=8*(4*n+16*n*n)+64*n*k+32*k)
    E = _stats(stats, "eligible_edges")
    J = _stats(stats, "distinct_deltas")
    complete_edges = reached_fit or r == "local penalties alone"
    stage("signed_interaction_and_debits", complete_edges, dimension=D, source_edges=present, dense_pairs=e, absent_pairs=e-present,
          mpfr100_log=present*16, mpfr100_conversion=present*16, mpfr100_rint=present*16,
          centered_integer_cells=present*16, contrast_subtractions=e*64,
          missing_mesh_dot_product_lanes=2*(e-present)*(16*VERTICES+8*NEIGHBORS),
          missing_mesh_fourth_powers=2*(e-present)*4*VERTICES, mesh_pair_comparison_cells=4*VERTICES**2,
          distinct_fees=J, distinct_fees_upper=min(e, 2047),
          grid_tuples=9**4, vertices=VERTICES, neighbors=NEIGHBORS,
          eligible=E, eligible_upper=e, orientations=2*E if E is not None else None,
          tiles=_ceildiv(E, 32) if E is not None else None,
          integer_dot_products_lanes=2*E*(16*VERTICES+8*NEIGHBORS) if E is not None else None,
          fourth_powers=2*E*4*VERTICES if E is not None else None,
          isqrt=E, endpoint_scatter_adds=2*e)
    d.update(eigensolves=solves, solve_dimension_cubes=D**3*solves if solves is not None else None,
             mpfr100_logs=16*present if complete_edges or r in ('non-weak edge','centered table range','row width range') else (0 if B is None else None),
             gram_lanes=D**3 if checked or r == 'Gram residual range' else (0 if early else None))
    if not early:
        steps = 24 if solves == 24 else (0 if solves == 1 else None)
        stage("proposal", checked, solves=solves, solves_upper=max_solves,
              matrix_dimension=D, solve_dimension_cubes=D**3*solves if solves else None,
              svd_shape=[6,16] if steps else ([] if steps==0 else None),
              steps=steps, projection_steps=12*steps if steps is not None else None,
              projection_and_final_matmul_lanes=2496*steps*n if steps is not None else None,
              softmax_exp64=steps*D if steps is not None else None,
              weighted_gradient_mul64_bounds=[20*n*steps,20*n*D*steps] if steps is not None else None,
              transform_count_bounds=[2,25] if steps else ([1,1] if steps == 0 else [1,25]),
              initial_top=sw.get("initial_top"))
        stage("integer_Gram", checked, signed_dot_product_lanes=D**3, residual_cells=D**2,
              diagonal_blocks=n, candidate_diameters=6*n, int64_matrix_bytes=8*D**2)
    if proof.get("score_ticks") and proof.get("cost_ticks"):
        scores, costs = proof["score_ticks"], proof["cost_ticks"]
        i = max(range(n), key=scores.__getitem__)
        d["limiter"] = dict(site=i, cost_ticks=costs[i], diameter_ticks=scores[i]-4*costs[i],
                            score_ticks=scores[i], max_pad=proof.get("max_pad"))
    if m is not None and m > 0 and B is not None and ell is not None:
        eta = 8*m/(1+8*m)
        U = ceil((F(347, 1000)*B + a["burn_exponent"])*n/m)
        d.update(eta=str(eta), predicted_U=U, nominal_open_with_burn=4*n*U+256*S)
        if (d["U"] != U or F(a["eta"]) != eta):
            d["discrepancies"].append("burn or eta")
        if support is not None:
            proxy = (F(3,2)+2*support)*ell/(2*eta*F(a["epsilon"]))
            star = next((x for x in CLOCK if x >= proxy), None)
            d.update(proxy=str(proxy), M_star=star, beyond_clock=star is None,
                     core_star=4*n*U+S*star if star else None)
        observed = dict(a.get("history") or [])
        prev = 0
        for count in CLOCK:
            d["looks"].append(dict(M=count, additional_core=S*(count-prev),
                                   cumulative_core=4*n*U+S*count,
                                   positive_numerator=count*eta>ell,
                                   reported_radius_ticks=observed.get(count)))
            prev = count
        stage("chain_setup", a.get("native_build") is not None,
                  support_ranges=4*k*n, dyadic_conversion_div64=16*k*n+4*k,
                  stats_bytes=64*k, coefficient_and_support_double_bytes=8*(16*n*k+4*k),
                  static_native_array_bytes=128*(4+32+64)+65536)
    _prefix(n, k, a, d)
    tracked = a.get("tick_history") or []
    d["telemetry"] = dict(observational=index!="G", copies=len(tracked),
        reached=[m for m,_ in tracked], converted_uint64=8*k*len(tracked),
        source_tick_bytes=64*k*len(tracked),
        retained_list_json_bytes=len(json.dumps(tracked,separators=(',',':')).encode()) if tracked else 0,
        final_extra_list_uint64=8*k if a.get("reciprocal_sum_ticks") else 0,
        unscored_records=len(tracked)-len(a.get("history") or []) if index!="G" else None)
    if a.get("history") and d["eta"]:
        count = len(a["history"])
        usable = sum(v*F(d["eta"]) > ell for v, _ in a["history"])
        phases.append(dict(phase="interleaved_looks", tag="derived for completed looks",
                           calls=count, positive_numerator=usable, sum_copy_bytes=2*64*k*count,
                           integer_endpoint_divisions=8*k*usable, simplex_projections=k*usable,
                           binary_search_trials_upper=41*k*usable))
    if a.get("radius_ticks") is not None or "gram_b64" in a:
        progressive = 'handle' in a or a.get('status')=='STATISTIC'
        stage("proof_pack_and_rows", 'gram_b64' in a, row_count=0 if progressive else 4*k,
              serialized_grid_rationals=0 if progressive else 12*k, gram_payload_bytes=4*D*D,
              coefficient_payload_bytes=64*k*n, gram_b64_bytes=len(a["gram_b64"]) if "gram_b64" in a else None,
              coefficients_b64_bytes=len(a["coefficients_b64"]) if "coefficients_b64" in a else None)
    d.update(actual_core_products=d['core_lower'] if d['core_lower']==d['core_upper'] else None,
             core_products=d['core'], known_core_products=d['core_lower'],
             name=index,n=n,k=k,present_edges=present,absent_pairs=e-present)
    return d
