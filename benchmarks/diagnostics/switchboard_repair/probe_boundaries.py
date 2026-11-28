"""Portable before/after probes; imports the caller-selected pgm checkout.

This diagnostic requires no round-4-only import, so the same file exercises the
pinned parent. It does not edit a checkout or use a benchmark-specific route.
"""
import argparse
from fractions import Fraction as F
import json
from pathlib import Path
import tempfile

from pgm.algorithms.block import integrated as ig
from pgm.planning import inspect_model


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--expect", choices=("parent", "repaired"), required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    records = {}
    with tempfile.TemporaryDirectory() as temporary:
        path = Path(temporary) / "renamable-star.uai"
        n = 70
        lines = ["MARKOV", str(n), " ".join(["2"] * n), str(n-1)]
        lines += [f"2 0 {v}" for v in range(1, n)]
        lines += ["4\n1 2 3 4" for _ in range(1, n)]
        path.write_text("\n".join(lines) + "\n")
        inspected = inspect_model(path)
        physical = inspected.get("physical_volume")
        records["oversized_unused_candidate"] = dict(
            repaired=physical is not None and physical["max_product"] == 4,
            forecast_refusal=inspected.get("forecast_refusal"), physical_volume=physical)
    model = dict(cards=[2, 2, 2], evidence={}, factors=[
        dict(scope=s, values=[F(1)] * 4) for s in ((0, 1), (1, 2), (0, 2))])
    original = ig.MBFloat.prepare_sampler
    calls = []
    def forbidden(*args, **kwargs):
        calls.append(True)
        raise RuntimeError("probe: forbidden PAC preparation was reached")
    ig.MBFloat.prepare_sampler = forbidden
    try:
        for route, delta, label in (("exact", F(1, 10**6), "exact_split"),
                                    ("auto", F(0), "zero_risk")):
            calls.clear()
            error = None
            try:
                result = ig.solve("bound-control.uai", 1, table_cap=1, enum_cap=1, mb_cap=4,
                    route=route, delta=delta, support_closure=False, evidence_expansion=False,
                    layered_contraction=False, ancestral_response=False, crosscheck=False,
                    model=model, binding={"model_sha256": "control", "evidence_sha256": "none"})
            except Exception as exc:
                result = {}; error = repr(exc)
            expected = "EXACT_ROUTE_UNAVAILABLE" if route == "exact" else "PAC_NOT_PERMITTED"
            records[label] = dict(repaired=not calls and result.get("outcome") == expected,
                                  forbidden_calls=len(calls), outcome=result.get("outcome"), error=error)
    finally:
        ig.MBFloat.prepare_sampler = original
    wanted = args.expect == "repaired"
    out = dict(expected=args.expect, imported_engine=ig.__file__, probes=records,
               all_expected=all(record["repaired"] == wanted for record in records.values()))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out))
    return 0 if out["all_expected"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
