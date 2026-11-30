"""Published-row attribution follows the retained result, not the last attempt."""
from pgm import InferenceRequest
from pgm import switchboard


def setup(monkeypatch, tmp_path, attempts):
    path = tmp_path / "not-read.uai"
    binding = {"model_sha256": "a" * 64, "evidence_sha256": "b" * 64}
    monkeypatch.setattr(switchboard, "inspect_model", lambda *a, **k: dict(
        binding=binding, cards=[2, 2], evidence={}, scopes=[], n_factors=0))
    choices = [dict(backend=name, allowance_fraction=1.0, structural_route="auto", reason="fixture")
               for name, _ in attempts]
    monkeypatch.setattr(switchboard, "candidate_plan", lambda *a: choices)
    def run(choice, request, deadline, folder, number):
        name, rows = attempts[number]
        record = dict(backend=name, accepted=True, outcome="PARTIAL" if rows else "REFUSED")
        return dict(binding=binding, outcome=record["outcome"], answers=rows,
                    query_problem={"fingerprint": choice["expected_problem"]},
                    positive_mass_witness=True), record
    monkeypatch.setattr(switchboard, "run_attempt", run)
    return InferenceRequest(path, budget=10)


def row(v, a, value="1/2"):
    return dict(variable=v, state=a, guarantee="EXACT", lo=value, hi=value, point=value,
                source={"backend": "forged", "attempt": 99})


def test_failed_fallback_does_not_own_earlier_publication(monkeypatch, tmp_path):
    request = setup(monkeypatch, tmp_path, [
        ("block", [row(0, 0), row(0, 1)]), ("quotient", [])])
    result = switchboard.solve(request).data
    assert result["outcome"] == "PARTIAL" and result["published"] == 2
    assert result["backend"] == "block" and result["last_attempted_backend"] == "quotient"
    assert result["publication_sources"] == [dict(backend="block", attempt=0, published=2)]
    assert all(r["source"] == dict(backend="block", attempt=0)
               for r in result["answers"] if r["guarantee"] != "NOT_PUBLISHED")


def test_mixed_producers_are_bound_to_their_own_attempt(monkeypatch, tmp_path):
    request = setup(monkeypatch, tmp_path, [
        ("block", [row(0, 0), row(0, 1)]),
        ("structural", [row(1, 0), row(1, 1)])])
    result = switchboard.solve(request).data
    assert result["outcome"] == "COMPLETE" and result["backend"] == "mixed"
    assert result["publication_sources"] == [dict(backend="block", attempt=0, published=2),
                                             dict(backend="structural", attempt=1, published=2)]


def test_late_suppression_clears_publication_provenance(monkeypatch, tmp_path):
    request = setup(monkeypatch, tmp_path, [("block", [row(0, 0), row(0, 1)])])
    expired = [False]
    original_empty = switchboard._empty
    def prepare_late_inventory(inventory):
        rows = original_empty(inventory)
        expired[0] = True
        return rows
    monkeypatch.setattr(switchboard, "_empty", prepare_late_inventory)
    monkeypatch.setattr(switchboard.time, "monotonic", lambda: 111.0 if expired[0] else 100.0)
    result = switchboard.solve(request).data
    assert result["outcome"] == "DEADLINE" and result["published"] == 0
    assert result["backend"] is None and result["publication_sources"] == []
    assert result["last_attempted_backend"] == "block"
    assert all("source" not in r for r in result["answers"])
