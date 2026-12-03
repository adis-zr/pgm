"""Same-seed balanced process-startup crossover, frozen before execution."""
import argparse
import json
from pathlib import Path
from types import SimpleNamespace
from benchmarks.external import adaptation21 as campaign


def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,required=True)
    for name in ('inventory','baseline','candidate','baseline-cache','candidate-cache'):
        p.add_argument('--'+name,type=Path,required=True)
    a=p.parse_args();a.comparators=False
    inventory=json.loads(a.inventory.read_text())
    inventory['tasks_by_cohort']={cohort:[t for t in tasks if t['name'] in
        ('HAILFINDER','fs-07--single2','fs-07--single8_loose')]
        for cohort,tasks in inventory['tasks_by_cohort'].items()}
    path=a.out.with_suffix('.inventory.json');path.write_text(json.dumps(inventory,indent=2)+'\n');a.inventory=path
    campaign.freeze(a)
    config=json.loads((a.out/'FREEZE.json').read_text());jobs=[]
    for rep,order in enumerate((('BASELINE','CANDIDATE'),('CANDIDATE','BASELINE'),
                                ('CANDIDATE','BASELINE'),('BASELINE','CANDIDATE')),1):
        for index,task in enumerate(config['tasks']):
            for arm in order:
                jobs.append(dict(id=f'{index:04d}-{arm}-r{rep}',task=index,arm=arm,seed=21,replicate=rep))
    config['jobs']=jobs;config['request_cap_sum_s']=sum(config['tasks'][j['task']].get('outer_seconds',20) for j in jobs)
    config['protocol']['startup_crossover']='Four same-seed paired repetitions, AB BA BA AB, same task predecessor order, no libDAI interleaving; no warmups discarded.'
    campaign.save(a.out/'FREEZE.json',config)
    campaign.run(a)


if __name__=='__main__':main()
