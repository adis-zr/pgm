#!/usr/bin/env python3
"""Benchmark-only ablation: use local hulls without neighbor propagation.

The public request, planner order, fallback trigger, runtime admission and proof
checks are unchanged. This wrapper is not an exposed inference policy.
"""
from __future__ import annotations
from copy import deepcopy


def install():
    import pgm.switchboard as switchboard
    from pgm.policies import automatic
    original=switchboard.candidate_plan
    def hull(meta,request,remaining,policy=None):
        choices=deepcopy(original(meta,request,remaining,policy))
        for choice in choices:
            if choice['backend']=='block':
                cfg=choice.get('configuration') or {}
                cfg['conditional_bounds']=dict(cfg.get('conditional_bounds') or {},max_passes=0)
                choice['configuration']=cfg
                choice['reason']=str(choice.get('reason',''))+'; benchmark-only conditional hull without propagation'
        return choices
    switchboard.candidate_plan=hull
    original_record=automatic.record
    def record():
        return dict(original_record(),benchmark_ablation='conditional_hull_max_passes_0')
    automatic.record=record


def main(argv=None):
    install()
    from pgm.__main__ import main as public_main
    return public_main(argv)


if __name__=='__main__':raise SystemExit(main())
