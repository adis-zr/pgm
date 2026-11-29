#!/usr/bin/env python3
"""Private benchmark ablation: request unchanged, all stream numerators evaluated.

The planner uses the legacy all-numerator cost in this arm, and conveys the same
choice to the native stream. This is not another public inference policy.
"""
from __future__ import annotations


def install():
    from pgm.policies import automatic
    original=automatic.candidates
    def unprojected(meta,request,remaining,**kwargs):
        return original(meta,request,remaining,project_stream=False)
    automatic.candidates=unprojected
    original_record=automatic.record
    def record():
        return dict(original_record(),benchmark_ablation='unprojected_stream')
    automatic.record=record


def main(argv=None):
    install()
    from pgm.__main__ import main as public_main
    return public_main(argv)


if __name__=='__main__':raise SystemExit(main())
