"""Transport controls for the new packet format; no inference or native builds."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import stat
import zipfile

import pytest


_PATH = Path(__file__).resolve().parents[1] / "benchmarks/external/packet13.py"
_SPEC = importlib.util.spec_from_file_location("packet13_controls", _PATH)
packet = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(packet)


@pytest.mark.parametrize("value", ["../escape", "a/../b", "/absolute", "a\\b", "a:b", "a//b", "a/./b", "a\x00b", ""])
def test_noncanonical_member_paths_are_rejected(value):
    with pytest.raises(packet.PacketError):
        packet.safe_relative(value)


@pytest.mark.parametrize("text", ['{"a":1,"a":2}', '{"a":NaN}', '{"a":Infinity}'])
def test_ambiguous_json_is_rejected(text):
    with pytest.raises(packet.PacketError):
        packet.strict_json(text)


def test_directory_verification_rejects_undeclared_raw_file(tmp_path):
    (tmp_path / "MANIFEST.json").write_text("{}")
    (tmp_path / "known.log").write_text("first outcome\n")
    files = {"known.log": dict(size=14, sha256=packet.sha(tmp_path / "known.log"))}
    packet.verify_directory(tmp_path, files, "MANIFEST.json")
    (tmp_path / "hidden.log").write_text("a second first outcome")
    with pytest.raises(packet.PacketError, match="undeclared"):
        packet.verify_directory(tmp_path, files, "MANIFEST.json")


def test_directory_verification_rejects_same_length_modification(tmp_path):
    (tmp_path / "MANIFEST.json").write_text("{}")
    (tmp_path / "raw").write_text("FAIL")
    files = {"raw": dict(size=4, sha256=packet.sha(tmp_path / "raw"))}
    (tmp_path / "raw").write_text("PASS")
    with pytest.raises(packet.PacketError, match="differs"):
        packet.verify_directory(tmp_path, files, "MANIFEST.json")


def test_zip_symlink_is_rejected(tmp_path):
    path = tmp_path / "links.zip"
    with zipfile.ZipFile(path, "w") as archive:
        info = zipfile.ZipInfo("link")
        info.create_system = 3
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        archive.writestr(info, "elsewhere")
    with zipfile.ZipFile(path) as archive, pytest.raises(packet.PacketError, match="links/special"):
        packet.zip_inventory(archive)


def test_zip_duplicate_is_rejected(tmp_path):
    path = tmp_path / "duplicates.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("raw.log", "first")
        with pytest.warns(UserWarning):
            archive.writestr("raw.log", "second")
    with zipfile.ZipFile(path) as archive, pytest.raises(packet.PacketError, match="Duplicate"):
        packet.zip_inventory(archive)


def test_campaign_raw_files_cannot_be_omitted(tmp_path):
    (tmp_path / "failed.json").write_text('{"outcome":"ERROR"}')
    with pytest.raises(packet.PacketError, match="may not be omitted"):
        packet.regular_inventory({"regression": tmp_path}, {"regression/failed.json": "unwanted"})


def test_environment_omission_is_disclosed_without_reading_symlinks(tmp_path):
    (tmp_path / "raw.log").write_text("first error")
    environment = tmp_path / "env"
    environment.mkdir()
    (environment / "pyvenv.cfg").write_text("home = /original")
    (environment / "python").symlink_to("/unavailable/python")
    inventory, omitted = packet.regular_inventory({"qualification": tmp_path}, {})
    assert set(inventory) == {"qualification/raw.log"}
    assert [value["path"] for value in omitted] == ["qualification/env"]
    assert "environment" in omitted[0]["reason"]


def test_archive_rejects_evidence_changed_after_inventory(tmp_path):
    source = tmp_path / "first.json"
    source.write_text("first failure")
    inventory, _ = packet.regular_inventory({"development": source}, {})
    source.write_text("changed and longer success")
    with zipfile.ZipFile(tmp_path / "out.zip", "w") as archive:
        with pytest.raises(packet.PacketError, match="changed after inventory"):
            packet.stable_copy_to_zip(archive, "development", *inventory["development"])


def frozen(cohort, candidate=None, harness=None):
    spec = packet.COHORTS[cohort]
    if candidate is None:
        candidate = packet.EXPECTED_FIRST_SOURCE if spec["role"] == "discovery_first" else "c" * 40
    if harness is None:
        harness = packet.EXPECTED_FIRST_SOURCE if spec["role"] == "discovery_first" else "d" * 40
    roots = {
        "baseline": dict(commit=packet.EXPECTED_BASELINE if spec["kind"] == "regression" else packet.EXPECTED_HELD,
                         path="/original/baseline", sources={"src/pgm/x.py": "1" * 64}),
        "candidate": dict(commit=candidate, path="/original/candidate", sources={"src/pgm/x.py": "2" * 64}),
        "harness": dict(commit=harness, path="/original/harness", sources={"benchmarks/external/x.py": "3" * 64}),
    }
    if spec["kind"] != "arithmetic":
        roots["held"] = dict(commit=packet.EXPECTED_HELD, path="/original/held", sources={"src/pgm/x.py": "1" * 64})
        return dict(schema=packet.COHORTS[cohort]["schema"], roots=roots)
    harness_root = roots.pop("harness")
    for value in roots.values():
        value["source_manifest"] = value.pop("sources")
    return dict(schema=packet.COHORTS[cohort]["schema"], roots=roots,
                harness_root=harness_root, harness={"return_arithmetic13.py": "3" * 64})


@pytest.mark.parametrize("cohort", list(packet.COHORTS))
def test_source_normalization_preserves_raw_freeze_and_declared_role(cohort):
    raw = frozen(cohort)
    original = json.dumps(raw, sort_keys=True)
    binding = packet.cohort_binding(raw, cohort, "4" * 64, {"validity": "FAIL", "recorded_cells": 3})
    first = packet.COHORTS[cohort]["role"] == "discovery_first"
    assert binding["candidate_commit"] == (packet.EXPECTED_FIRST_SOURCE if first else "c" * 40)
    assert binding["harness_commit"] == (packet.EXPECTED_FIRST_SOURCE if first else "d" * 40)
    assert binding["role"] == packet.COHORTS[cohort]["role"]
    assert binding["recorded_result"]["validity"] == "FAIL"
    assert json.dumps(raw, sort_keys=True) == original


def test_original_path_deny_list_includes_tools_inputs_and_mapping_keys():
    value = dict(roots={"candidate": {"path": "/creator/code"}},
                 native={"/creator/native.so": "hash"}, inputs=["/creator/input.uai"],
                 python="/creator/env/bin/python", relative="inputs/model.uai")
    assert packet.original_absolute_paths(value) == {
        Path("/creator/code"), Path("/creator/native.so"),
        Path("/creator/input.uai"), Path("/creator/env/bin/python")}


def identity_record():
    return dict(schema="PGM_QUERY_PROPERTIES_PACKET_13", delivery_commit="f" * 40, qualified_commit="b" * 40,
                    qualified_first_commit=packet.EXPECTED_FIRST_QUALIFIED,
                    baseline_commit=packet.EXPECTED_BASELINE, held_commit=packet.EXPECTED_HELD,
                    bundle_sha256="1" * 64, evidence_sha256="2" * 64,
                    qualification=dict(commit="b" * 40, role="primary_final"),
                    qualification_first=dict(commit=packet.EXPECTED_FIRST_QUALIFIED, role="discovery_first"),
                    omitted_checkout_commits=[], cohorts={
                        name: packet.cohort_binding(frozen(name), name, "4" * 64, {})
                        for name in packet.COHORTS})


def test_check_repo_rejects_unqualified_production(monkeypatch, tmp_path):
    identity = identity_record()
    calls = []

    def fake_git(repo, *args):
        calls.append(args)
        if args == ("rev-parse", "HEAD"):
            return identity["delivery_commit"]
        if args[:2] == ("diff", "--name-only") and args[2] == identity["qualified_commit"]:
            return "src/pgm/policies/automatic.py"
        return ""

    monkeypatch.setattr(packet, "git", fake_git)
    with pytest.raises(packet.PacketError, match="production differs"):
        packet.check_repo(tmp_path, identity)
    assert any(args[:2] == ("merge-base", "--is-ancestor") for args in calls)


@pytest.mark.parametrize("cohort", ["regression", "dense", "arithmetic"])
@pytest.mark.parametrize("field", ["candidate", "harness"])
def test_every_primary_candidate_and_harness_must_equal_final(monkeypatch, tmp_path, cohort, field):
    identity = identity_record()
    identity["cohorts"][cohort] = packet.cohort_binding(frozen(cohort, **{field: "e" * 40}), cohort, "4" * 64, {})

    def fake_git(repo, *args):
        if args == ("rev-parse", "HEAD"):
            return identity["delivery_commit"]
        if args[:4] == ("diff", "--name-only", "e" * 40, identity["delivery_commit"]):
            return "src/pgm/inference/certificate.py"
        return ""

    monkeypatch.setattr(packet, "git", fake_git)
    with pytest.raises(packet.PacketError, match="production differs within primary_final"):
        packet.check_repo(tmp_path, identity)


def test_first_source_is_compared_to_first_qualification_not_final(monkeypatch, tmp_path):
    identity = identity_record()
    calls = []

    def fake_git(repo, *args):
        calls.append(args)
        if args == ("rev-parse", "HEAD"):
            return identity["delivery_commit"]
        if args[:2] == ("diff", "--name-only") and args[2] in {packet.EXPECTED_FIRST_SOURCE, packet.EXPECTED_FIRST_QUALIFIED} and args[3] == identity["delivery_commit"]:
            return "src/pgm/inference/certificate.py"
        return ""

    monkeypatch.setattr(packet, "git", fake_git)
    result = packet.check_repo(tmp_path, identity)
    groups = result["production_equal_groups"]
    assert groups["primary_final"]["reference_commit"] == identity["delivery_commit"]
    assert groups["discovery_first"] == dict(reference_commit=packet.EXPECTED_FIRST_SOURCE,
        commits=sorted([packet.EXPECTED_FIRST_SOURCE, packet.EXPECTED_FIRST_QUALIFIED]))
    assert ("merge-base", "--is-ancestor", packet.EXPECTED_FIRST_SOURCE, identity["delivery_commit"]) in calls
    assert ("diff", "--name-only", packet.EXPECTED_FIRST_QUALIFIED, packet.EXPECTED_FIRST_SOURCE, "--", *packet.PRODUCTION) in calls
    assert not any(args[:2] == ("diff", "--name-only") and args[2] in {packet.EXPECTED_FIRST_SOURCE, packet.EXPECTED_FIRST_QUALIFIED} and args[3] == identity["delivery_commit"] for args in calls)


def test_first_qualification_must_equal_first_scored_source(monkeypatch, tmp_path):
    identity = identity_record()

    def fake_git(repo, *args):
        if args == ("rev-parse", "HEAD"):
            return identity["delivery_commit"]
        if args[:4] == ("diff", "--name-only", packet.EXPECTED_FIRST_QUALIFIED, packet.EXPECTED_FIRST_SOURCE):
            return "src/pgm/policies/automatic.py"
        return ""

    monkeypatch.setattr(packet, "git", fake_git)
    with pytest.raises(packet.PacketError, match="production differs within discovery_first"):
        packet.check_repo(tmp_path, identity)


@pytest.mark.parametrize("cohort", ["regression_first", "arithmetic_first"])
@pytest.mark.parametrize("field", ["candidate", "harness"])
def test_first_frozen_source_and_harness_are_pinned(cohort, field):
    with pytest.raises(packet.PacketError, match="fixed discovery revision"):
        packet.normalized_roots(frozen(cohort, **{field: "e" * 40}), cohort)


@pytest.mark.parametrize("cohort", ["regression_first", "arithmetic_first"])
def test_first_campaign_identity_cannot_be_omitted(cohort):
    identity = identity_record()
    del identity["cohorts"][cohort]
    with pytest.raises(packet.PacketError, match="both immutable first-pass"):
        packet.validate_identity(identity)


@pytest.mark.parametrize("cohort", ["regression_first", "arithmetic_first"])
@pytest.mark.parametrize("field", ["candidate", "harness"])
def test_first_identity_cannot_substitute_another_ancestor(cohort, field):
    identity = identity_record()
    identity["cohorts"][cohort][field + "_commit"] = "e" * 40
    identity["cohorts"][cohort]["source_commits"][field] = "e" * 40
    with pytest.raises(packet.PacketError, match="First-pass source/harness identity differs"):
        packet.validate_identity(identity)


def test_primary_cannot_claim_discovery_role_to_escape_equality():
    identity = identity_record()
    identity["cohorts"]["regression"]["role"] = "discovery_first"
    with pytest.raises(packet.PacketError, match="role/kind differs"):
        packet.validate_identity(identity)


def test_first_qualification_identity_is_required_and_fixed():
    identity = identity_record()
    identity["qualified_first_commit"] = "e" * 40
    identity["qualification_first"]["commit"] = "e" * 40
    with pytest.raises(packet.PacketError, match="fixed qualification"):
        packet.validate_identity(identity)


def test_evidence_selection_requires_both_first_campaigns_and_qualification():
    assert {"regression_first", "arithmetic_first", "qualification_first"} <= packet.REQUIRED_EVIDENCE
