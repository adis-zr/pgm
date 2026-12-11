"""Same-process access to the accepted switchboard via the frozen FM44 auto arm.

The caller owns total wall time and the process-tree memory limit. As in FM44,
budget is the public API allowance and api_s excludes surrounding bookkeeping.
"""
from fractions import Fraction
from pathlib import Path
from time import monotonic
from types import SimpleNamespace

if __package__ and "." in __package__:
    from ..fm44 import baseline
else:
    # Also support a controller launched by filename from outside the checkout.
    from importlib.util import module_from_spec, spec_from_file_location
    _spec = spec_from_file_location("fm44_baseline", Path(__file__).resolve().parents[1] / "fm44" / "baseline.py")
    baseline = module_from_spec(_spec)
    _spec.loader.exec_module(baseline)


def public(model, variables, epsilon, delta, seed, budget):
    """Return a validated FM44 auto record for all free variables or a list of IDs."""
    import pgm
    from pgm.model.uai import SourceRefused
    from pgm.planning import PlanningRefused
    from pgm.validation.publication import AdapterRefused

    if variables != "all":
        if not isinstance(variables, list) or any(type(v) is not int for v in variables):
            raise ValueError("variables must be 'all' or a list of integer variable IDs")
        variables = list(variables)
    args = SimpleNamespace(model=Path(model), variables=variables, arm="auto",
                           epsilon=Fraction(epsilon), delta=Fraction(delta),
                           seed=seed, budget=float(budget), memory_mib=3072)
    binding, queries = baseline.demand(args.model, args.variables)
    request = pgm.InferenceRequest(args.model, args.budget, args.memory_mib,
                                   args.epsilon, args.delta, args.seed, "auto",
                                   None if variables == "all" else queries)
    started = monotonic()
    try:
        result = baseline.public(request, {})
    except (AdapterRefused, PlanningRefused, SourceRefused) as exc:
        result = dict(outcome=exc.kind, diagnostics=dict(reason=exc.reason))
    row = baseline.summarize(args, result, binding, queries, monotonic() - started)
    row["route"] = "public"
    return row
