"""External installed-wheel public caller and physical-plan replay driver."""
import argparse
import json
from pathlib import Path
import time


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('kind',choices=['public','kernel'])
    parser.add_argument('--task',type=Path,required=True)
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--plan',type=Path)
    parser.add_argument('--seconds',type=float,default=120)
    args=parser.parse_args()
    task=json.loads(args.task.read_text())
    if args.kind=='public':
        import pgm
        import importlib.util
        assert importlib.util.find_spec('research') is None
        assert importlib.util.find_spec('benchmarks') is None
        result=pgm.infer(task['model'],budget=args.seconds,memory_mib=3072,
            epsilon=task['epsilon'],delta=task['delta'],mode=task['mode'],
            seed=task['seed'],queries=task['queries']).to_dict()
        result['installation']={'pgm':pgm.__file__,'research_unavailable':True,'benchmarks_unavailable':True}
    else:
        started=time.monotonic();deadline=started+args.seconds
        from pgm.model.uai import load_bound
        from pgm.algorithms.promedas import rare_causes as C
        from pgm.algorithms.promedas.plan import Plan
        from pgm.algorithms.promedas.execute import execute
        bound=load_bound(task['model'],expected_binding=task['binding'],memory_bytes=3072<<20)
        family=C.recognize(bound.model,deadline)
        plan=Plan.from_record(json.loads(args.plan.read_text()))
        assert list(map(list,plan.question.coordinates))==task['queries']
        result=execute(family,plan,deadline=deadline)
        result.update(binding=bound.binding,plan=plan.record(),elapsed_s=time.monotonic()-started)
    args.out.write_text(json.dumps(result,sort_keys=True,indent=2)+'\n')


if __name__=='__main__':main()
