"""One installed public call. Only designated diagnostic jobs change controller ranking."""
import time
start = time.monotonic()
import hashlib
import importlib.machinery
import importlib.util
import json
from pathlib import Path
import sys

import pgm

task, inputs, out, installed = map(Path, sys.argv[1:])
job = json.loads(task.read_text())
assert Path(pgm.__file__).resolve().parent == installed
assert all(importlib.util.find_spec(name) is None for name in ("research", "benchmarks"))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def save(path, obj):
    path.write_text(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")

model = inputs / job["model"]
query = inputs / job["query"]
queries = json.loads(query.read_text())
assert sha(query) == job["query_sha256"] and len(queries) == job["requested"]
assert dict(model_sha256=sha(model), evidence_sha256=sha(Path(str(model) + ".evid"))) == job["binding"]
force = job.get("force")
trace = dict(force=force, hook="FM41 diagnostic rank only", automatic_winner=None)

class Unavailable(RuntimeError):
    """No admitted first instruction for this diagnostic. No attempt was launched."""

def rank(module):
    ordinary_winner = module.winner

    def choose(quotes):
        # Run normal comparison, including all quote checks. The production selector
        # rechecks both admissions and *this first route's* remaining window after this.
        selected = ordinary_winner(quotes)
        assert set(quotes) == {"stream", "support"}
        trace.update(automatic_winner=selected, quotes=quotes)
        return force

    module.winner = choose

def guard(module):
    ordinary_candidates = module.candidates

    def checked(meta, request, remaining, **kwargs):
        choices = ordinary_candidates(meta, request, remaining, **kwargs)
        decision = meta.get("method_choice") or {}
        first = choices[0] if choices else {}
        native = (first.get("configuration") or {}).get("native_exact") or {}
        route = first.get("structural_route")
        trace.update(method_choice=decision, first_route=route, first_reason=first.get("reason"),
                     first_backend=first.get("backend"), remaining_at_entry=remaining)
        if (first.get("backend") != "structural" or route != force
                or (force == "support" and (not native.get("identity")
                    or native["identity"] != meta.get("native_forecast") or native.get("support_scout")))):
            trace.update(candidates=choices, facts={k: meta.get(k) for k in (
                "binding", "query_contract", "pairwise_forest", "binary_pairwise_bipartite",
                "stream_native_admissible", "stream_query_forecast_refusal", "stream_query_forecast",
                "native_forecast", "native_forecast_refusal", "bipartition_sizes")})
            raise Unavailable(decision.get("reason") or "requested route lacks a first admitted instruction")
        if decision.get("status") == "PRICED":
            assert decision["selected"] == force and decision["quotes"] == trace["quotes"]
            assert {x["structural_route"] for x in choices[:2]} == {"stream", "support"}
            assert all(x["configuration"]["choice_id"] == decision["id"] for x in choices[:2])
        return choices

    module.candidates = checked

class OnLoad:
    """Wrap only after normal lazy source-module execution inside the measured call."""
    pending = {"pgm.policies.automatic": guard, "pgm.planning.pairwise": rank}

    def find_spec(self, fullname, path, target=None):
        if fullname not in self.pending:
            return None
        install = self.pending.pop(fullname)
        spec = importlib.machinery.PathFinder.find_spec(fullname, path, target)
        assert isinstance(spec.loader, importlib.machinery.SourceFileLoader)
        execute = spec.loader.exec_module

        def decorate(module):
            execute(module)
            install(module)

        spec.loader.exec_module = decorate
        if not self.pending:
            sys.meta_path.remove(self)
        return spec

if force is not None:
    assert force in ("stream", "support") and job["mode"] == "deterministic"
    assert not (OnLoad.pending.keys() & sys.modules.keys())
    sys.meta_path.insert(0, OnLoad())

before = time.monotonic()
try:
    res = pgm.infer(str(model), budget=job["inner"], memory_mib=job["memory_mib"],
                    epsilon=job["epsilon"], delta=job["delta"], mode=job["mode"],
                    seed=job["seed"], queries=queries)
except Unavailable as exc:
    returned = time.monotonic()
    assert force is not None
    trace.update(reason=str(exc), status="UNAVAILABLE", attempts=[])
    copied = time.monotonic()
    save(out.parent / "unavailable.json", trace)
    written = time.monotonic()
    complete, policy, outcome = False, "automatic", "UNAVAILABLE"
else:
    returned = time.monotonic()
    data = res.to_dict()
    copied = time.monotonic()
    save(out, data)
    written = time.monotonic()
    complete, policy, outcome = res.complete, res.policy, res.outcome
    if force is not None:
        trace.update(status="RETURNED", outcome=outcome,
                     attempt_routes=[a.get("structural_route") for a in data["attempts"]])
if force is not None:
    save(out.parent / "diagnostic.json", trace)
loaded = {name: str(mod.__file__) for name, mod in sys.modules.copy().items()
          if (name == "pgm" or name.startswith("pgm.")) and getattr(mod, "__file__", None)}
assert all(Path(p).resolve().is_relative_to(installed) for p in loaded.values())
save(out.parent / "probe.json", dict(
    complete=complete, policy=policy, installation=pgm.__file__, pgm_imports=loaded,
    force=force, no_research_import=True, script_start=start, api_start=before,
    api_return=returned, output_written=written, pre_api_s=before-start,
    api_call_s=returned-before, copy_s=copied-returned, serialization_s=written-copied))
print(job["id"], outcome, force or "ordinary")
