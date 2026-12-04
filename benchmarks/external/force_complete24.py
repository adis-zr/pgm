"""Counterfactual sole route: charge its construction, omit competing search."""
import argparse


def install(backend):
    import pgm.switchboard as board
    from pgm.policies import automatic
    inspect = board.inspect_model
    def forced_inspection(*args, **kw):
        kw['compete'] = backend == 'block'
        kw['forecast'] = backend != 'block'
        return inspect(*args, **kw)
    board.inspect_model = forced_inspection
    from benchmarks.external.force_backend5 import install as force
    force(backend)
    # A signed competitor is already a complete plan. For native execution use
    # the full-allowance source plan; no unpriced support scout is part of this arm.
    original = board.candidate_plan
    def candidate(meta, request, remaining, policy=None):
        choices = original(meta, request, remaining, policy)
        if backend == 'structural':
            for c in choices:
                native = (c.get('configuration') or {}).get('native_exact')
                if native is not None:
                    native.update(support_scout=False, scout_seconds=0., source_dag_fallback=False)
        return choices
    board.candidate_plan = candidate


def main():
    p=argparse.ArgumentParser();p.add_argument('--force-backend',required=True,choices=('block','structural'))
    args,rest=p.parse_known_args();install(args.force_backend)
    from pgm.__main__ import main as cli
    cli(rest)

if __name__=='__main__':main()
