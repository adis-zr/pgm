"""Owned research request: recognize, compile the complete path, execute it."""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import time

from pgm.model.uai import read_uai
from research.promedas30 import rare_causes as C
from .plan import compile
from .execute import execute


def run(a):
    started=time.monotonic();deadline=started+a.seconds
    model,binding=read_uai(a.model);queries=json.loads(a.queries.read_text()) if a.queries else None
    plan=None
    def commit(d):
        d.update(binding=binding,elapsed_s=time.monotonic()-started,plan=plan.record() if plan else None,
                 engine='research bounded complementary representations')
        tmp=a.out.with_suffix('.tmp');tmp.write_text(json.dumps(d,indent=2)+'\n');tmp.replace(a.out)
    try:
        f=C.recognize(model,deadline)
        plan=compile(f,queries,epsilon=F(a.epsilon),memory_bytes=a.memory_mib<<20,forced=a.force,deadline=deadline)
        d=execute(f,plan,deadline=deadline,on_commit=commit)
    except C.Refused as error:
        d=dict(outcome=str(error).split(':')[0],reason=str(error),answers=[],positive_mass_witness=False,
               queries=queries,epsilon=a.epsilon,delta='0',work=dict(endpoint_operations=0,arithmetic={}))
    commit(d)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('model',type=Path);p.add_argument('--queries',type=Path)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--epsilon',default='1/200')
    p.add_argument('--seconds',type=float,default=120);p.add_argument('--memory-mib',type=int,default=2048)
    p.add_argument('--force',choices=['rare','findings']);run(p.parse_args())
