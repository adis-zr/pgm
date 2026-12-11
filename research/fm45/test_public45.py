"""Focused controls for the FM45 protected public path."""
import json
from fractions import Fraction
from hashlib import sha256

import pytest

if __package__ and "." in __package__:
    from . import public45
else:
    import public45


@pytest.fixture()
def case(tmp_path):
    path = tmp_path / "toy.uai"
    path.write_text("MARKOV\n3\n2 2 2\n2\n2 0 1\n1 2\n4\n1 2 3 4\n2\n2 5\n")
    (tmp_path / "toy.uai.evid").write_text("1 1 0")
    return path


def test_focused_public(case):
    row = public45.public(str(case), [0], "1/200", "0", 173, 4.)
    assert row["complete"] and row["published"] == row["K"] == 2
    assert row["binding"] == {
        "model_sha256": sha256(case.read_bytes()).hexdigest(),
        "evidence_sha256": sha256(b"1 1 0").hexdigest(),
    }
    assert (row["arm"], row["route"], row["seed"], row["delta"]) == ("auto", "public", 173, "0")
    assert row["positive_mass_witness"] and row["guarantee"] in {"EXACT", "DETERMINISTIC"}
    for a in row["answers"]:
        assert a["variable"] == 0
        target = Fraction(1 + 2*a["state"], 4)
        assert Fraction(a["lo"]) <= target <= Fraction(a["hi"])
    json.dumps(row, allow_nan=False)


@pytest.mark.parametrize("variables", [[], [1], [3], [-1], [0, 0], [True], "0"])
def test_reject_bad_query(case, variables):
    with pytest.raises(ValueError):
        public45.public(str(case), variables, "1/200", "1/1000000", 173, 4.)


def test_reject_different_binding(case, monkeypatch):
    def mismatch(request, trace):
        return dict(binding={"model_sha256": "different"}, outcome="REFUSED")

    monkeypatch.setattr(public45.baseline, "public", mismatch)
    with pytest.raises(RuntimeError, match="source binding mismatch"):
        public45.public(str(case), "all", "1/200", "1/1000000", 173, 4.)


def test_no_rows_without_time(case):
    row = public45.public(str(case), "all", "1/200", "1/1000000", 173, 1e-8)
    assert not row["complete"] and not row["answers"]
    assert row["K"] == 4 and row["published"] == 0
