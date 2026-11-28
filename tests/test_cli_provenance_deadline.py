"""The CLI's final publication decision also owns its provenance summary."""
import json

import pytest

from pgm import __main__ as cli
from pgm.contracts import InferenceResult


@pytest.mark.parametrize("crossing", ["before_staging", "during_write", "none"])
def test_cli_provenance_matches_the_committed_rows(tmp_path, monkeypatch, crossing):
    clock = {"now": 100.0}
    rows = [dict(var=0, variable=0, state=a, lo="1/2", hi="1/2", point="1/2",
                 guarantee="EXACT", source=dict(backend=backend, attempt=a))
            for a, backend in enumerate(("block", "structural"))]
    sources = [dict(backend="block", attempt=0, published=1),
               dict(backend="structural", attempt=1, published=1)]
    result = dict(outcome="COMPLETE", guarantee="EXACT", published=2,
                  max_published_radius=0, hard_deadline_respected=True, wall_s=0.8,
                  backend="mixed", publication_sources=sources,
                  last_attempted_backend="quotient", answers=rows)

    def infer(*args, **kwargs):
        # The API itself completed in time. Only CLI publication may expire.
        clock["now"] = 100.8
        return InferenceResult(result)

    monkeypatch.setattr(cli, "infer", infer)
    monkeypatch.setattr(cli.time, "monotonic", lambda: clock["now"])
    dumps = json.dumps

    def encode(value, *args, **kwargs):
        encoded = dumps(value, *args, **kwargs)
        if crossing == "before_staging" and value.get("outcome") == "DEADLINE":
            clock["now"] = 101.1
        return encoded

    monkeypatch.setattr(cli.json, "dumps", encode)
    fdopen = cli.os.fdopen
    staged = []

    class StageWriter:
        def __init__(self, stream):
            self.stream = stream

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.stream.close()

        def write(self, text):
            staged.append(json.loads(text))
            count = self.stream.write(text)
            if crossing == "during_write":
                clock["now"] = 101.1
            return count

    monkeypatch.setattr(cli.os, "fdopen", lambda *a, **kw: StageWriter(fdopen(*a, **kw)))
    output = tmp_path / "result.json"
    cli.main(["--input", str(tmp_path / "unused.uai"), "--output", str(output),
              "--budget", "1"])
    actual = json.loads(output.read_text())

    assert actual["api_wall_s"] == 0.8
    assert actual["api_hard_deadline_respected"] is True
    assert actual["last_attempted_backend"] == "quotient"
    assert [(r["var"], r["variable"], r["state"]) for r in actual["answers"]] == [
        (0, 0, 0), (0, 0, 1)]
    assert len(staged) == 1

    if crossing == "none":
        assert actual["outcome"] == "COMPLETE" and actual["published"] == 2
        assert actual["backend"] == "mixed" and actual["publication_sources"] == sources
        assert actual["answers"] == rows
        assert actual["hard_deadline_respected"] is True and actual["wall_s"] <= 1
    else:
        assert actual["outcome"] == "DEADLINE" and actual["published"] == 0
        assert actual["backend"] is None and actual["publication_sources"] == []
        assert actual["guarantee"] == "NONE" and actual["max_published_radius"] is None
        assert actual["hard_deadline_respected"] is False and actual["wall_s"] > 1
        assert all(set(r) == {"var", "variable", "state", "guarantee"}
                   and r["guarantee"] == "NOT_PUBLISHED" for r in actual["answers"])
        # The second crossing must replace an actually staged normal result;
        # the first must suppress before that normal payload is ever staged.
        assert staged[0]["outcome"] == ("COMPLETE" if crossing == "during_write" else "DEADLINE")
        if crossing == "during_write":
            assert staged[0]["publication_sources"] == sources
