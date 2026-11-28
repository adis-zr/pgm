#!/usr/bin/env python3
"""Benchmark-only forced method, through the unmodified public controller.

The forced arm is a counterfactual comparison, never a public policy. All input
inspection, admission, worker isolation, positive witness, publication, cleanup
and automatic prospective risk allocation remain in the charged request.
"""
from __future__ import annotations
import argparse


def install(backend):
    import pgm.switchboard as switchboard
    from pgm.policies import automatic
    original = switchboard.candidate_plan

    def forced(meta, request, remaining, policy=None):
        choices = original(meta, request, remaining, policy)
        selected = next((dict(choice) for choice in choices if choice['backend'] == backend),
                        dict(backend=backend, structural_route='auto', configuration=None))
        if (backend == 'structural' and request.mode != 'exact'
                and not meta.get('pairwise_forest') and selected.get('structural_route') != 'stream'):
            # Reprice the actual compiled action against this counterfactual's
            # whole allowance; do not retain a quarter-budget admission refusal.
            hint = bool(meta.get('support_reduction_hint'))
            identity = automatic._admitted_identity(meta, request, max(0.0, remaining))
            scout = min(automatic.SUPPORT_SCOUT_SECONDS, max(0.0, remaining) * automatic.SUPPORT_SCOUT_FRACTION) if hint else 0.0
            selected.update(structural_route='support', configuration={'native_exact': dict(
                identity=identity, support_scout=hint, scout_seconds=scout,
                rows_per_second=automatic.NATIVE_ROWS_PER_SECOND, source_dag_fallback=True)})
        selected.update(allowance_fraction=1.0,
                        reason='benchmark-only forced '+backend+'; same contract and prospective policy risk; '+str(selected.get('reason','not listed by automatic')))
        return [selected]

    switchboard.candidate_plan = forced
    original_record = automatic.record
    def record():
        return dict(original_record(), benchmark_forced_backend=backend,
                    benchmark_force_scope='sole candidate, full remaining attempt allowance, automatic risk shares unchanged')
    automatic.record = record


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--force-backend',required=True,choices=('structural','block','quotient','response'))
    args, rest=parser.parse_known_args(argv)
    install(args.force_backend)
    from pgm.__main__ import main as public_main
    public_main(rest)

if __name__=='__main__':main()
