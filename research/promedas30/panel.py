"""Frozen, explicitly synthetic growth and hidden-difficulty controls."""
import argparse
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

from benchmarks.work.derive_panel import write


def model(R, strength=1):
    ps = [F(1, 16)] + [F(strength, 64*R)]*(R-1)
    factors = [dict(scope=(r,), values=[1-p, p]) for r, p in enumerate(ps)]
    ev = {}; next_var = R
    for j in range(R):
        theta = [F(0)] + [F(1+(int(sha256(f'promedas30:{j}:{r}'.encode()).hexdigest(), 16) % 3), 4)
                          for r in range(1, R)]
        prev = 0
        for r in range(1, R):
            g = next_var; next_var += 1
            tp = theta[0] if r == 1 else F(0)
            zero = [F(1), tp, theta[r], tp*theta[r]]
            factors.append(dict(scope=(g, r, prev), values=zero+[1-x for x in zero])); prev = g
        y = next_var; next_var += 1
        factors.append(dict(scope=(y, prev), values=[F(3, 4), F(0), F(1, 4), F(1)])); ev[y] = 1
    return dict(cards=[2]*next_var, factors=factors, evidence=ev)


def generate(out):
    out.mkdir(parents=True, exist_ok=False)
    tasks, models = [], []
    for R in (8, 16, 24, 32, 48, 64):
        for strength in ((1, 4, 16) if R in (8, 32, 64) else (1,)):
            name = f'dense-causes{R}-prior{strength}'
            path = out/(name+'.uai'); m, b = write(path, model(R, strength))
            unobserved = [v for v in range(len(m['cards'])) if v not in m['evidence']]
            models.append(dict(name=name, model=str(path.resolve()), roots=R, findings=R,
                               strength=strength, **b))
            for scope, vs in [('single', [0]), ('all', unobserved)]:
                tasks.append(dict(name=name+'--'+scope, model_name=name, model=str(path.resolve()),
                    panel='growth' if strength == 1 else 'hidden-difficulty', x=R, scope=scope,
                    total_variables=len(unobserved), queries=[(v, s) for v in vs for s in (0, 1)],
                    epsilon='1/200', delta='1/1000000', mode='auto', roots=R, findings=R,
                    strength=strength, provenance='synthetic noisy-OR mechanism control', **b))
    (out/'INVENTORY.json').write_text(json.dumps(dict(models=models, tasks=tasks), indent=2)+'\n')
    print(json.dumps(dict(models=len(models), tasks=len(tasks))))


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('out', type=Path); generate(p.parse_args().out)
