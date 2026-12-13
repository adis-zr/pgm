"""Read-only public-path ledger adapted from dense_scaling_1/commoncost.py. No pgm import, fitting, inference or replayed search.

Counters describe this study's generated bridges, not arbitrary UAI models.
See COST.md for inclusions, bounds, units and the clock partition.
"""
from __future__ import annotations
import json
import re
from hashlib import sha256

CAP = 3 << 30
WORKER_PHASES = ('source_parse_s', 'query_transport_s', 'query_problem_s',
                 'adapter_s', 'checkpoint_s', 'normalization_s')
CONTROLLER_PHASES = ('inspection_s', 'query_problem_s', 'planning_s',
                     'attempts_s', 'publication_s')


def _take(record, *keys):
    return {key: (record or {}).get(key) for key in keys}


def _residual(total, *parts):
    return None if total is None or None in parts else total - sum(parts)


def _bytes(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'),
                      allow_nan=False).encode()


def descriptor(n, k, F, A, epsilon_denominator=200, delta_denominator=1000000,
               memory=CAP):
    # All requests are explicit. Empty evidence, mode auto, unit seed.
    count = n + 3 + F + A + 1 + 12*k + 6
    budget = (1, epsilon_denominator, 1, delta_denominator, 1)
    enc = lambda x: max(1, (x.bit_length()+7)//8)
    extra = sum(enc(x)-1 for x in (*budget, memory, F))
    return dict(descriptor_charge_bytes=8192 + 128*n + 160*F + 128*A + 224*4*k + 4*sum(map(enc, budget)),
                int_encodings=count, digest_updates=7 + 3*count,
                sha256_bytes=(len(b'query-problem-1model_sha256evidence_sha256autoexplicit')
                              + 128 + count*10 + extra))


def _forecast(n, k, E, V, size, desc, r):
    p = r.get('planning') or {}
    jf = p.get('joint_field') or {}
    attempts = r.get('attempts') or []
    dispatch = r.get('dispatch') or []
    field = next((a for a in attempts if
                  (a.get('configuration') or {}).get('joint_field')), None)
    charge = p.get('inspection_memory_estimate_bytes')
    E = n*(n-1)//2  # select() prices the dense array, including missing pairs
    units = 256 * (36*n*n + 16*n*k)
    terms = dict(constant=.65, entries=V/100000, pairs=E/2500,
                 dimension=(4*n)**3/40000000, first_look=units/500000000)
    # Reproduce the planner's forward binary64 expression exactly.
    quote = (.65 + V / 100_000 + E / 2_500
             + (4*n)**3 / 40_000_000 + units / 500_000_000)
    workspace = (224 << 20) + 1024*V + 8192*n*n + 2048*n*k + desc['descriptor_charge_bytes']
    combined = workspace + charge + 12*size if charge is not None else None
    available = jf.get('available_s')
    checks = None
    if available is not None and combined is not None:
        reason = ('insufficient combined memory' if combined > CAP else
                  'opening forecast exceeds response window' if quote > available else None)
        checks = dict(status=jf.get('status') == ('PLANNED' if reason is None else 'INELIGIBLE'),
                      reason=jf.get('reason') == reason,
                      dimensions=(jf.get('pairs'), jf.get('matrix_dimension'), jf.get('target_sites'))
                                 == (E, 4*n, k),
                      workspace=jf.get('workspace_bytes') == workspace,
                      quote=jf.get('opening_forecast_s')==quote,
                      first_look=jf.get('first_checkpoint_products') == units,
                      updates=jf.get('max_sample_updates') == 262144*8*n)
    observed_phase = ((field or {}).get('last_worker_phase') or {}).get('phase') or ''
    solver_report = ((field or {}).get('mechanism') or {}).get('joint_field')
    dispatch_known = bool(r.get('execution_plan'))
    planned = (jf.get('status') == 'PLANNED') if dispatch_known else None
    # "launched" requires an actual supervisor start. A stop before spawn
    # can leave an attempt record without a supervisor.
    launched = (('supervisor_create_time' in field) if field else
                (False if dispatch_known else None))
    entered = (True if solver_report or observed_phase.startswith('field.')
               else False if launched is False else None)
    return dict(native_refusal=p.get('forecast_refusal'), native_work_quote=p.get('native_forecast'),
                order=[d['backend'] for d in dispatch] if dispatch_known else None,
                fractions=[d['allowance_fraction'] for d in dispatch] if dispatch_known else None,
                admissions=(r.get('return_boundaries') or {}).get('optional_admissions'),
                status=jf.get('status'), reason=jf.get('reason'), planned=planned, launched=launched,
                solver_entered=entered, opening_s=jf.get('opening_forecast_s'),
                available_s=available, estimate_remaining_s=None if available is None else available/.90,
                workspace_bytes=jf.get('workspace_bytes'), combined_bytes=combined if jf else None,
                window_slack_s=None if available is None else available-quote,
                attempt_allowance_s=(field or {}).get('allowance_s'),
                checks=checks, matches=all(checks.values()) if checks else None,
                formula_only=dict(opening_s=quote, terms_s=terms, first_look_products=units,
                                  workspace_bytes=workspace, combined_bytes=combined))


def _legacy(n, E, V, mech, bits):
    """Charge legacy even if it shared an adapter with an unsuccessful field."""
    jf = mech.get('joint_field') or {}
    if not (jf.get('legacy_attempted') or mech.get('interaction_builder_requested')
            or mech.get('route') == 'spectral_heatbath_response'):
        return None
    D = 4*n
    w = mech.get('witness') or {}
    c = w.get('construction') or {}
    misses = (w.get('cache') or {}).get('misses')
    proof_pairs = len(w['attempts']) if 'attempts' in w else None
    max_bits = 80 + (bits+3).bit_length() + 5 + (E+1).bit_length() + 4
    limb_charge = 64 + 8*((max_bits+29)//30)
    metadata = 8192 + 256*(n + E)
    matrix = 16*D*D + 8*D + 40*(2*n+1) + 4096
    follow = (8*D + 40*(2*n+1) + 1024 + 4096 +
              max(24*D*D + 512*D + 4096, 40*D*D + 8192))
    scratch = 4096 + (160 + 4*limb_charge)*16*E + (128+8*limb_charge)*24
    cache = ((V+255)//256)*256*512
    peak = max(metadata + matrix + scratch + cache, matrix + follow)
    available = (128 << 20) - n*(56 + 8*4 + 4*128)
    expected = 'exact-grid-integer-centering/1' if peak <= available else 'exact-fraction-centering/1'
    grid = c.get('method') == 'exact-grid-integer-centering/1'
    integer = None
    if grid and c.get('completed'):
        integer = dict(endpoint_grid_shifts=32*E,
                       center_products=96*E, center_add_sub=96*E,
                       row_col_grand_sum_inputs=72*E, width_sub=32*E,
                       width_cross_products=32*E, accumulator_add=32*E,
                       int_bit_bound=c.get('integer_bit_bound'))
    # A factor poll precedes every pair. A cache poll precedes the miss
    # after each 256 completed distinct logs. These bound different counters.
    refusal = mech.get('refusal') or {}
    reason = str(refusal.get('reason') or '') if isinstance(refusal, dict) else str(refusal)
    f = re.search(r'spectral witness: factor (\d+)', reason)
    m = re.search(r'rational-log cache \((\d+) entries\)', reason)
    ov = re.search(r'spectral witness: outward conversion \((\d+) entries\)', reason)
    centered = 16*E if w or ov else 16*int(f[1]) if f else None
    lookup = V if w or ov else 4*n+centered if f else None
    reported_misses = misses if misses is not None else int(m[1]) if m else None
    cholesky_max = 2*proof_pairs if proof_pairs is not None else 10
    return dict(
        refusal=refusal, legacy_refusal=mech.get('legacy_refusal'),
        canonical_charge_bytes=mech.get('canonical_charge_bytes'),
        canonical_unary_fraction_mul=4*n if 'canonical_charge_bytes' in mech else None,
        constructor_identity=mech.get('constructor_live_ledger_identity'),
        preflight=dict(integer_bits_bound=max_bits, integer_charge=limb_charge, integer_peak_bytes=peak, available_bytes=available, expected=expected,
                       observed=c.get('method'), matches=(expected == c.get('method') and
                       (c.get('admission') or {}).get('integer_peak_upper_bytes') == peak) if c else None),
        construction=c or None, witness_cache=w.get('cache'),
        witness_log_lookups=lookup, witness_log_lookups_upper=V,
        distinct_logs_completed=reported_misses, distinct_logs_upper=V,
        series_inner_iterations=16*reported_misses if reported_misses is not None else None,
        centered_entries=centered,
        outward_entry_pairs=(16*E if w else int(ov[1]) if ov else None),
        integer_arithmetic=integer,
        fraction_center_add_sub=(96*E if c.get('completed') and not grid else None),
        eigvalsh_dimension=D, eigvalsh_calls=1 if w else None, eigvalsh_calls_upper=1,
        proposed_width=w.get('width'), proved_width=w.get('width_proved', w.get('eligible')),
        eligible=w.get('eligible'), cholesky_calls=2*proof_pairs if proof_pairs is not None else None,
        cholesky_upper=dict(sqrt=cholesky_max*2*D, div=cholesky_max*2*D*(D-1),
                            interval_dot_terms=cholesky_max*D*(D-1)*(D-2)//6),
        # These are independent counters only if a chain was constructed.
        checkpoint_plan=mech.get('checkpoint_plan'), transitions=mech.get('transitions'),
        chain=mech.get('chain'), samples=mech.get('checkpoints_completed'),
        response_checks=(mech.get('response') or {}).get('checker_calls'))


def _block(n, k, F, A, V, mech, engine, last, scale_bits):
    base = mech.get('primary_mechanism') or mech
    tables = base.get('table_adaptation') or {}
    policy = base.get('memory_policy') or {}
    stages = []
    dense = (base.get('blocks') == F and base.get('separator_vars') == n
             and base.get('eliminated_vars') == 0)
    for raw in tables.get('stages') or []:
        inst, work = raw.get('instruction') or {}, raw.get('work') or {}
        cap, traffic, groups = inst.get('cap'), work.get('entries'), work.get('groups')
        draws = raw.get('draws')
        # Stage draws are confirmed complete batches only. Actual entrance
        # into the sampler and any aborted tail are separate questions.
        prefix = None
        if dense and draws is not None:
            prefix = dict(draws=draws, uniform64=n*draws, sampler_threshold_mul=n*draws,
                          sampler_logq_accumulations=n*draws,
                          sampler_direct_exp2_upper=4*n*draws,
                          sampler_direct_log2_upper=2*n*draws,
                          sampler_table_add_upper=4*(F+groups)*draws if groups is not None else None,
                          response_index_int64_mul=A*draws, response_log_sum_add=F*draws,
                          response_exp2_upper=draws, response_log_reads_bytes=8*F*draws,
                          indicator_stores=k*draws, moment_mul=5*4*k*draws,
                          moment_add_sub=7*4*k*draws)
        completed = raw.get('preparation_s') is not None or (base.get('mb_cap') == cap and
                                                            'mb_forward_bytes_actual' in base)
        params = None
        if policy.get('cap_used') == cap and policy.get('planned_forward_bytes') is not None:
            Q = policy['planned_forward_bytes']//8
            P = ((traffic-15*Q)//3 if traffic is not None else None)
            params = dict(full_tape_products=P, full_tape_rescales=Q,
                          full_tape_sum_or_max_binary_ops=3*Q, full_tape_traffic_entries=traffic,
                          traffic_identity=3*P+15*Q == traffic if P is not None else None,
                          forward_complete=completed,
                          sampler_log2_entries_if_built=policy['planned_log_bytes']//8
                          if 'planned_log_bytes' in policy else None)
        stages.append(dict(slot=inst.get('slot'), cap=cap, risk=inst.get('delta'),
                           outcome=raw.get('end_reason'), transaction=raw.get('transaction'),
                           work_quote=work, tape=params, completed_prefix=prefix,
                           full_tape_products_upper=traffic//3 if traffic is not None else None,
                           raw=_take(raw,'draws','elapsed_s','construction_s','preparation_s',
                                     'stream_s','certificate_s','phases_s','refusal','resumptions')))
    closure = base.get('support_closure') or {}
    committed = None
    if dense:
        committed = dict(integerization_lcm_calls=F, fraction_times_integer=V,
                         scale_integer_mul=F, scale_bits_exact=scale_bits,
                         contraction_candidate_checks=n, contraction_size_integer_mul=A-n,
                         contracted_eliminations=base.get('eliminated_vars'),
                         cast_and_rescale_entries=V if 'float_convert' in engine or tables else None)
    return dict(closure=closure or None, unchanged_dense_separator=dense,
                front_end=committed, stages=stages if tables else None,
                recognizers={key: (base.get(key) or {}).get('status') for key in
                             ['evidence_expansion','layered_contraction','ancestral_response']},
                memory_policy=policy or None, allocation=tables.get('risk'),
                decisions=tables.get('counts'), planning_s=tables.get('planning_s'),
                total_draws=tables.get('total_draws'), winning_or_returned_stage=_take(
                   base, 'route','mb_cap','mb_splits','Kq','eps_num','ESS','max_X','X_mean',
                   'draws','batch_used','abandoned_batches','anytime_return','response_plan',
                   'pac_retirement','certificate_coordinate_inversions','cert_evals',
                   'sampling_plan','exact_route','memory_policy','recovery_resource_plan'),
                conditional=mech.get('conditional_bounds'), last_phase=last)


def _attempt(a, i, n, k, E, F, A, V, size, desc, bits, scale_bits):
    timing = a.get('worker_timings') or {}
    cpu = a.get('worker_cpu_timings') or {}
    phases = (a.get('worker_resources') or {}).get('stages') or {}
    backend = a.get('backend')
    receipt = a.get('supervisor_receipt') or {}
    last = (a.get('last_worker_phase') or {}).get('phase')
    mech = a.get('mechanism') or {}
    jf = mech.get('joint_field')
    launch = 'supervisor_create_time' in a or bool(receipt)
    parsed = bool(a.get('worker_problem') or 'query_transport_s' in timing or
                  last in ('query_transport_s','query_problem_s','adapter_s','checkpoint_s','normalization_s')
                  or str(last).startswith(('field.', 'block.', 'conditional.')))
    plan_used = bool('adapter_s' in timing or str(last).startswith(('field.', 'block.', 'conditional.'))
                     or last == 'adapter_s' or a.get('checkpoint_recovery',{}).get('validated'))
    engine = a.get('worker_engine_phases_s') or {}
    interval = a.get('wall_s')
    worker_elapsed = a.get('worker_wall_s')
    packet = None
    if a.get('execution_plan_fingerprint'):
        fields = ('backend','structural_route','allowance_fraction','reason',
                  'planning_evidence','configuration')
        instruction = {x:a[x] for x in fields if x in a}
        body = _bytes(dict(schema='pgm.execution-plan/1', problem=a.get('expected_problem'),
                           policy='automatic',instruction=instruction))
        if sha256(body).hexdigest() == a['execution_plan_fingerprint']:
            packet = dict(body_bytes=len(body), packet_bytes=len(_bytes(
                dict(body=body.decode(),fingerprint=a['execution_plan_fingerprint']))))
    return dict(
        index=i, backend=backend, outcome=a.get('outcome'), accepted=a.get('accepted'),
        published=a.get('published'), risk=a.get('delta'), reason=a.get('reason'),
        wall_s=interval, rss_bytes=a.get('peak_tree_rss_bytes') if launch else None,
        launched=launch, window=a.get('execution_window'), parsed=parsed if parsed or not launch else None,
        source_read_bytes_lower=size if parsed else 0, source_read_bytes_upper=size if launch or parsed else 0,
        plan_consumption_observed=plan_used if plan_used or not launch else None, reconstructed_packet=packet,
        last_phase=a.get('last_worker_phase'), checkpoint_recovery=a.get('checkpoint_recovery'),
        cleanup=_take(a,'cleanup','cleanup_final','cleanup_interrupt','completion_reconciliation'),
        supervisor=_take(receipt,'outcome','wall_s','rss_samples','peak_tree_rss_bytes',
                         'total_process_cpu_s','launch_setup_s','ownership_journal_scan',
                         'natural_completion','signals_sent','nested_groups_registered'),
        timing=dict(worker_wall_s=worker_elapsed, controller_cpu_s=a.get('controller_cpu_s'),
                    worker_cpu_entry_s=cpu.get('entry_process_s'),
                    worker_other_s=_residual(worker_elapsed,*timing.values()) if timing else None,
                    # Fallback when a worker wall is missing: entire attempt is
                    # the unexplained elapsed interval, no recovered wall invented.
                    outer_other_s=interval if worker_elapsed is None else _residual(interval,worker_elapsed),
                    engine_subclocks_overlap=engine or None,
                    field_inside_adapter_s=(jf or {}).get('total_inside_s')),
        phases=[dict(name=name,wall_s=timing.get(name),cpu_s=cpu.get(name),resources=phases.get(name))
                for name in WORKER_PHASES],
        query_transport=a.get('query_transport'), worker_projection=a.get('worker_publication_projection'),
        legacy=_legacy(n,E,V,mech,bits) if backend == 'response' else None,
        block=_block(n,k,F,A,V,mech,engine,last,scale_bits) if backend == 'block' else None,
        other=_take(mech,'route','stats','structural_info','features','canonical','refusal','termination',
                    'live_memory_named_bytes','exploration_used_s','streams_created','adapter_refusal')
              if backend not in ('response','block') else None)


def ledger(answer, n, k, E, bits, scale_bits, model_bytes, evidence_bytes, query_bytes=None):
    """Public counters from a raw answer and sealed byte counts, including null answers."""
    F, A, V = n+E, n+2*E, 4*n+16*E
    desc = descriptor(n,k,F,A)
    size = model_bytes+evidence_bytes
    r = answer or {}
    p = r.get('planning') or {}
    bound = bool(r.get('binding') and p.get('source_entries') == V)
    graph = ((p.get('forecast_refusal') or {}).get('kind') == 'FORECAST'
             and n >= 32 and '63-bit' in str(p['forecast_refusal'].get('reason')))
    source = dict(model_bytes=model_bytes,evidence_bytes=evidence_bytes,query_bytes=query_bytes,
                  edges=E, factors=F, entries=V, axes=A,
                  model_tokens=3+n+2*F+A+V, max_input_bits_estimate=p.get('max_input_bits_estimate'),
                  query_compilation=desc, inspection_complete=bound,
                  inspection_charge_bytes=p.get('inspection_memory_estimate_bytes'),
                  worker_bound_charge_bytes=4096+12*size+160*V+256*4*n+128*A+320*F+64+16*F,
                  inspection_detail=(p.get('inspection_resources') or {}).get('stages'))
    if bound:
        source.update(lexical_table_tests=V, table_shape_int_mul=2*A, union_find_unions=E,
                      adjacency_appends=2*E, inventory_coordinates=4*n)
        if p.get('support_hint_evaluated') and not p.get('support_hint_refusal'):
            source.update(support_observe_calls=V,active_support_values=4*n+13*E,
                          support_axis_visits=4*n+26*E,mask_shift_ops=4*n+17*E)
    if graph:
        source.update(min_product_scope_visits=F, directed_inserts=2*E, heap_scores=n,
                      capped_volume_integer_mul=31*n, heap_pops=1,
                      completed_eliminations=0, refinement_launched=False)
    plan = r.get('execution_plan') or {}
    if plan.get('metadata_bytes') is not None:
        count = plan['attempts']
        source.update(plan_body_sha256_bytes=(plan['metadata_bytes']-4096-8192*count)//8,
                      plan_root_sha256_bytes=64*(count+1),plan_charge_bytes=plan['metadata_bytes'],
                      candidate_count=count, planning_evidence_charge_bytes=4096+16384*count)
    attempts = [_attempt(a,i,n,k,E,F,A,V,size,desc,bits,scale_bits) for i,a in enumerate(r.get('attempts') or [])]
    timing, cpu = r.get('phase_timings') or {}, r.get('phase_cpu_timings') or {}
    resources = (r.get('phase_resources') or {}).get('stages') or {}
    phases = [dict(name=name,wall_s=timing.get(name) if name in resources else None,
                   cpu_s=cpu.get(name) if name in resources else None, resources=resources.get(name))
              for name in CONTROLLER_PHASES]
    wall = r.get('wall_s')
    totals = dict(wall_s=wall, residual_s=None, attempts_residual_s=None,
                  source_read_bytes_lower=None,source_read_bytes_upper=None,
                  fractions_parsed_lower=None,fractions_parsed_upper=None)
    if wall is not None and all(name in timing for name in CONTROLLER_PHASES):
        totals.update(residual_s=_residual(wall, *[timing[name] for name in CONTROLLER_PHASES]),
                      attempts_residual_s=_residual(timing['attempts_s'], *[a['wall_s'] for a in attempts]))
    if answer:
        lower = sum(a['source_read_bytes_lower'] for a in attempts)//size
        upper = sum(a['source_read_bytes_upper'] for a in attempts)//size
        totals.update(source_read_bytes_lower=(int(bound)+lower)*size,
                      source_read_bytes_upper=(1+upper)*size,
                      source_sha256_bytes_lower=(int(bound)+lower)*size,
                      source_sha256_bytes_upper=(1+upper)*size,
                      fractions_parsed_lower=lower*V, fractions_parsed_upper=upper*V)
    return dict(arm="G",n=n,k=k,source=source,forecast=_forecast(n,k,E,V,size,desc,r),
                phases=phases, attempts=attempts if answer else None, totals=totals)
