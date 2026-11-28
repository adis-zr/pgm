"""Once-frozen diagnostic budget reserve, not a production policy proposal."""
import functools
import json
from pathlib import Path

def install(path, seconds):
    from pgm.algorithms.block import integrated
    if seconds != 0.25:
        raise ValueError('This diagnostic freezes one reserve: 0.25 seconds')
    original = integrated.solve
    @functools.wraps(original)
    def solve(model_path, budget, *args, **kwargs):
        if budget <= seconds:
            raise ValueError('Diagnostic request cannot admit the fixed reserve')
        Path(path, 'RESERVE.json').write_text(json.dumps(dict(
            original_engine_budget_s=budget, reduced_engine_budget_s=budget-seconds,
            reserve_s=seconds, construction_cutoff_advance_s=seconds*kwargs.get('construct_share',0.5),
            interpretation='Diagnostic only. Outer worker deadline and all publication checks remain unchanged.'),indent=2)+'\n')
        return original(model_path, budget-seconds, *args, **kwargs)
    integrated.solve = solve
    return original
