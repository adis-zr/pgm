"""Single owned research execution, with raw source and query identities."""
import argparse
from dataclasses import asdict
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path
import time

from pgm.model.uai import read_uai
from . import rare_causes as C


def run(args):
    start = time.monotonic(); phase = 'source'; ledger = {}; plan = None
    model, binding = read_uai(args.model)
    queries = json.loads(args.queries.read_text()) if args.queries else None
    try:
        phase = 'recognition'; family = C.recognize(model, start+args.seconds)
        phase = 'planning'; plan = C.compile_query(family, queries, start+args.seconds)
        phase = 'execution'
        out = C.execute(family, plan, epsilon=F(args.epsilon), deadline=start+args.seconds,
                        memory_bytes=args.memory_mib << 20, ledger=ledger)
    except C.Refused as error:
        out = dict(outcome=str(error).split(':')[0], reason=str(error), answers=[],
                   positive_mass_witness=False, stopped_phase=phase,
                   work=dict(ledger, endpoint_operations=sum(ledger.get('arithmetic', {}).values())))
    out.update(binding=binding, queries=queries, elapsed_s=time.monotonic()-start,
               epsilon=args.epsilon, delta='0', engine='research two-cause enclosure',
               plan=asdict(plan) if plan else None)
    args.out.write_text(json.dumps(out, indent=2)+'\n')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('model', type=Path); p.add_argument('--queries', type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--epsilon', default='1/200'); p.add_argument('--seconds', type=float, default=120)
    p.add_argument('--memory-mib', type=int, default=2048)
    run(p.parse_args())
