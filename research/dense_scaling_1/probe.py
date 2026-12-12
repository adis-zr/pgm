"""Private DS1 controls and optional *construction only* diagnosis.

Launch with the installed current interpreter -I -B. This module never
participates in public calls. Tiny controls use the original kernel and OS
randomness, reading (never modifying) the private tape after each call.
Reconstruction never initializes the sampler.
"""
import time

ORIGIN = time.monotonic()

import argparse
from base64 import b64encode
from contextlib import contextmanager
import ctypes as ct
from fractions import Fraction as F
from hashlib import sha256
import importlib.util
import json
import math
from pathlib import Path
import sys

import numpy as np
import pgm
from pgm.algorithms.fields import native, solver, spectral
from pgm.model.uai import load_bound
from pgm.planning import fields
from pgm.planning.problem import QueryProblem

CLOCK = time.perf_counter_ns
SOURCE = 'f5715e80526d6928b51029f6e43a0ba597f9a220cadb0610e55722d4d6b70cd7'
CAP = 3 << 30
TAPE = 8192


def require(ok, message):
    if not ok:
        raise ValueError(message)


class _Layout(ct.Structure):
    """Read-only view of native.cpp::Joint at the pinned Linux LP64 ABI."""
    _fields_ = [('n', ct.c_int), ('k', ct.c_int),
                ('ptrs', ct.c_void_p * 5), ('x', ct.c_int * 128),
                ('probabilities', ct.c_double * 512), ('totals', ct.c_uint64 * 1024),
                ('tape', ct.c_uint64 * TAPE), ('cursor', ct.c_int),
                ('words', ct.c_uint64), ('observations', ct.c_int), ('failed', ct.c_bool)]


def tiny(bound, problem, spec, deadline):
    n, k = len(spec['free']), len(spec['sites'])
    require(n in (4, 8) and k == (1 if n == 4 else 8), 'private tiny scope')
    require(sys.platform == 'linux' and sys.byteorder == 'little'
            and ct.sizeof(_Layout) == 78408 and _Layout.tape.offset == 12848
            and sha256(native.SOURCE.read_bytes()).hexdigest() == SOURCE, 'private observer ABI')
    original = native.Chain
    diag = dict(purpose='private control only', public_credit=False, n=n, k=k,
                abi=1, source_sha256=SOURCE, tape_offset=_Layout.tape.offset,
                refill_words=TAPE, batches=[], looks=[], wrapped_ns=0, inner_ns=0,
                counters=dict(updates=0, observations=0, words=0, update_products=0,
                              snapshot_products=0, correction_products=0,
                              conditional_divisions=0, reciprocal_divisions=0))
    tally = diag['counters']
    stream = bytearray()

    class Observed(original):
        def run(self, steps, observe, rep=1):
            t = CLOCK()
            before = tally['words']
            require(steps*rep <= TAPE and self.handle, 'one refill per call')
            inner = CLOCK()
            super().run(steps, observe, rep)
            diag['inner_ns'] += CLOCK() - inner
            used = self.words_used()
            view = _Layout.from_address(self.handle)
            require(self.metadata['source_sha256'] == SOURCE and self.metadata['abi'] == 1
                    and (view.n, view.k) == (n, k) and list(view.ptrs) ==
                    [int(a.ctypes.data) for a in self.refs] and not view.failed
                    and used == view.words == before + steps*rep
                    and view.cursor == (used - 1) % TAPE + 1, 'reported state or layout')
            # The maximum native batch here is 8,192 updates. A refill
            # overwrites exactly one full tape, including any unused tail.
            if used > len(stream)//8:
                stream.extend(bytes(view.tape))
            require(len(stream) == ((used + TAPE - 1)//TAPE)*TAPE*8, 'refill capture')
            z = rep if observe else 0
            tally['words'] = used
            tally['updates'] += used - before
            tally['observations'] += z
            require(view.observations == tally['observations'], 'native snapshot counter')
            # Source-level scalar lanes inferred from measured native events.
            tally['update_products'] += 4*n*(used - before)
            tally['snapshot_products'] += 4*n*n*z
            tally['correction_products'] += 16*k*n*z
            tally['conditional_divisions'] += 4*n*z
            tally['reciprocal_divisions'] += 8*k*z
            diag['batches'].append([steps, observe, rep, used, view.observations])
            diag['wrapped_ns'] += CLOCK() - t

        def sums(self):
            t = CLOCK()
            inner = CLOCK()
            out = super().sums()
            diag['inner_ns'] += CLOCK() - inner
            diag['looks'].append([tally['observations'], out.tolist()])
            diag['wrapped_ns'] += CLOCK() - t
            return out

    native.Chain = Observed
    try:
        result = solver.solve(bound, problem, spec, deadline)
    finally:
        native.Chain = original
    t = CLOCK()
    raw = stream[:8*tally['words']]
    diag.update(tape_b64=b64encode(raw).decode('ascii'), tape_sha256=sha256(raw).hexdigest(),
                fetched_bytes=len(stream), stream_packing_ns=CLOCK()-t,
                observer_residual_ns=diag['wrapped_ns'] - diag['inner_ns'])
    result['diagnostic'] = diag
    return result


@contextmanager
def construction_trace(a):
    """Preserve even the failing candidate before construct's positivity check."""
    interaction, charges, bound = spectral._interaction, spectral._site_charges, spectral._bound
    eig = np.linalg.eigh
    sw = a['spectral_work']
    started = time.monotonic()

    def interaction_t(*args, **kwargs):
        A = interaction(*args, **kwargs)
        sw['interaction_sha256'] = sha256(A.tobytes()).hexdigest()
        return A

    def charges_t(*args, **kwargs):
        fees = charges(*args, **kwargs)
        sw.update(cost_ticks=fees, row_build_s=time.monotonic()-started)
        return fees

    def eigen_t(*args, **kwargs):
        values, vectors = eig(*args, **kwargs)
        top = float(values[-1])
        sw.setdefault('initial_top', top)
        sw.setdefault('tops', []).append(top)
        sw['eigensolves'] = len(sw['tops'])
        return values, vectors

    def bound_t(A, idx, costs, L):
        now = time.monotonic()
        sw['fit_s'] = now - started - sw['row_build_s']
        m, proof = bound(A, idx, costs, L)
        sw['check_s'] = time.monotonic()-now
        a.update(margin_m=str(m), proof=proof, gram_b64=solver._pack(L=L.astype(np.int32)))
        return m, proof

    spectral._interaction, spectral._site_charges = interaction_t, charges_t
    spectral._bound, np.linalg.eigh = bound_t, eigen_t
    try:
        yield
    finally:
        spectral._interaction, spectral._site_charges = interaction, charges
        spectral._bound, np.linalg.eigh = bound, eig


def reconstruct(bound, problem, spec, deadline):
    """Use each production construction function once. No alternate fit."""
    free, sites = spec['free'], spec['sites']
    n = len(free)
    require(n in (32, 64, 128), 'reconstruction size')
    a = dict(spec, problem_fingerprint=problem.fingerprint, status='CONSTRUCTION_REFUSED',
             groups=[[i] for i in free], spectral_work=dict(dimension=4*n, pairs=n*(n-1)//2))
    diag = dict(purpose='post-seal construction only', public_credit=False, sampling=False)
    start = time.monotonic()
    try:
        tabs = solver.folded(bound, deadline)
        u, pairs, c, h, B = native.arrays(bound.cards, free, tabs, sites, deadline=deadline)
        j = sites.index(57*n//64)
        a.update(B=B, coefficient_sha256=sha256(c.tobytes()).hexdigest(),
                 single_sha256=sha256(c[j:j+1].tobytes()).hexdigest(),
                 padding_ticks=h.tolist(), coefficients_b64=solver._pack(coefficients=c))
        diag['fold_arrays_pack_s'] = time.monotonic() - start
        with construction_trace(a):
            m, proof, witness, stats = spectral.construct(bound.cards, free, tabs, deadline=deadline)
        require(m == F(a['margin_m']) > 0 and proof == a['proof']
                and stats['eigensolves'] == a['spectral_work']['eigensolves'], 'trace mismatch')
        a['spectral_work'].update(stats)
        g = m/n
        hg = spec['stride']*g
        a.update(eta=str(hg/(1+hg)), burn=math.ceil((F(347, 1000)*B+spec['burn_exponent'])/g),
                 status='POSITIVE_CONSTRUCTION')
    except (ValueError, ArithmeticError, TimeoutError, MemoryError, OSError) as exc:
        a.update(reason=str(exc)[:240], refusal_kind=type(exc).__name__)
    a['total_inside_s'] = time.monotonic() - start
    return dict(binding=bound.binding, mechanism=dict(joint_field=a), diagnostic=diag)


def main():
    p = argparse.ArgumentParser()
    for arg in ('model', 'query', 'answer'):
        p.add_argument(arg, type=Path)
    p.add_argument('scope', type=str.upper, choices=['SINGLE', 'ALL'])
    p.add_argument('n', type=int)
    p.add_argument('--reconstruct', action='store_true')
    args = p.parse_args()
    isolated = (sys.flags.isolated and sys.flags.dont_write_bytecode
                and not Path(pgm.__file__).resolve().is_relative_to(Path(__file__).resolve().parents[2])
                and importlib.util.find_spec('research') is None)
    require(isolated, 'isolated installed package required')
    print(json.dumps(dict(isolated=True, pgm=str(Path(pgm.__file__).resolve()),
                          executable=sys.executable, sys_path=sys.path, cwd=str(Path.cwd()))), flush=True)
    deadline = ORIGIN + 19.5
    req = json.loads(args.query.read_bytes())
    expected = 'all' if args.scope == 'ALL' else [57*args.n//64]
    require(req['sites'] == expected and req['kind'] == 'marginal'
            and F(req['epsilon']) == F(1, 200) and F(req['delta']) == F(1, 10**6), 'query')
    coordinates = None if expected == 'all' else [(i, a) for i in expected for a in range(4)]
    bound = load_bound(args.model, memory_bytes=CAP)
    require(bound.cards == [4]*args.n and not bound.evidence, 'model')
    problem = QueryProblem.from_bound(bound, queries=coordinates, epsilon=F(req['epsilon']),
        request_delta=F(req['delta']), mode='auto', seed=1, memory_bytes=CAP, deadline=deadline)
    choice = fields.choice(problem)
    fields.validate(problem, choice, 'automatic')
    action = reconstruct if args.reconstruct else tiny
    result = action(bound, problem, choice['configuration']['joint_field'], deadline)
    result['diagnostic']['elapsed_before_json_s'] = time.monotonic() - ORIGIN
    args.answer.write_text(json.dumps(result, default=str, allow_nan=False) + '\n')
    print(json.dumps({key: val for key, val in result['diagnostic'].items()
                      if key not in ('tape_b64', 'looks', 'batches')}), flush=True)
    if not args.reconstruct:
        require(result['outcome'] == 'COMPLETE', 'private field control refused')


if __name__ == '__main__':
    main()
