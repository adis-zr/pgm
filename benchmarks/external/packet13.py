#!/usr/bin/env python3
"""Build and independently restore/replay a portable PGM round13 review packet.

Authenticate the outer ZIP using a separately supplied hash before executing this
script. Integrity/replay success does not imply the experiment passed. Inference,
native builds, and archived executable execution are never part of replay.
"""
from __future__ import annotations
import argparse
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile

EXPECTED_BASELINE = "8effacbba4db06de5fc7314fec25067b2b32d274"
EXPECTED_HELD = "d1d6520aff5a3a7e59e799f3e0c7734f784df814"
EXPECTED_FIRST_SOURCE = "870cf843b11f3f166366f0c9c2a863660cb374b0"
EXPECTED_FIRST_QUALIFIED = "b963eb5e8ef54ddc101918d03c1e8658b1ae10bc"
COHORTS = {
    "regression": dict(kind="regression", role="primary_final", module="return_boundaries12", schema="PGM_RETURN_BOUNDARIES_12",
                       reports=("ANALYSIS.json", "PAIRS.json", "REPORT.md"),
                       roots={"baseline", "held", "candidate", "harness"}),
    "dense": dict(kind="dense", role="primary_final", module="query_properties13_dense", schema="PGM_QUERY_PROPERTIES_DENSE_13",
                  reports=("ANALYSIS.json", "REPORT.md"),
                  roots={"baseline", "held", "candidate", "harness"}),
    "arithmetic": dict(kind="arithmetic", role="primary_final", module="return_arithmetic13", schema="PGM_RETURN_ARITHMETIC_13",
                       reports=("ANALYSIS.json",), roots={"baseline", "candidate", "harness"}),
}
for _kind in ("regression", "arithmetic"):
    COHORTS[_kind + "_first"] = dict(COHORTS[_kind], role="discovery_first")
REQUIRED_FILES = {"pgm.bundle", "EVIDENCE.zip", "IDENTITY.json", "PACKET13.py", "README.md"}
REQUIRED_EVIDENCE = set(COHORTS) | {"qualification", "qualification_first", "development"}
MAX_MANIFEST_BYTES = 32 << 20
MAX_FILE_BYTES = 8 << 30
MAX_TOTAL_BYTES = 64 << 30
PRODUCTION = ("src/pgm", "pyproject.toml")
ZIP_DATE = (2026, 12, 1, 0, 0, 0)

class PacketError(ValueError):
    pass


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def strict_json(data):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise PacketError("Duplicate JSON key: " + key)
            out[key] = value
        return out
    def invalid_constant(value):
        raise PacketError("Nonfinite JSON constant: " + value)
    return json.loads(data, object_pairs_hook=pairs, parse_constant=invalid_constant)


def json_file(path):
    path = Path(path)
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_MANIFEST_BYTES:
        raise PacketError("Missing, linked, or oversized JSON record: " + str(path))
    return strict_json(path.read_bytes())


def safe_relative(name):
    if (not isinstance(name, str) or not name or name == "." or "\\" in name or ":" in name
            or any(ord(c) < 32 for c in name)):
        raise PacketError("Unsafe relative path: " + repr(name))
    value = PurePosixPath(name)
    if value.is_absolute() or ".." in value.parts or "." in value.parts or value.as_posix() != name:
        raise PacketError("Unsafe/noncanonical relative path: " + repr(name))
    return name


def manifest_files(manifest, *, excluded):
    if not isinstance(manifest, dict) or not isinstance(manifest.get("files"), dict):
        raise PacketError("Manifest must contain a files object")
    files = manifest["files"]
    if excluded in files:
        raise PacketError("Manifest must exclude its own record")
    total = 0
    for name, record in files.items():
        safe_relative(name)
        if (not isinstance(record, dict) or type(record.get("size")) is not int
                or not 0 <= record["size"] <= MAX_FILE_BYTES
                or not isinstance(record.get("sha256"), str)
                or re.fullmatch(r"[0-9a-f]{64}", record["sha256"]) is None):
            raise PacketError("Invalid file record: " + name)
        for parent in PurePosixPath(name).parents:
            if str(parent) != "." and str(parent) in files:
                raise PacketError("File/directory path collision: " + name)
        total += record["size"]
    if total > MAX_TOTAL_BYTES:
        raise PacketError("Declared payload exceeds bounded verifier size")
    return files


def verify_directory(root, files, manifest_name):
    root = Path(root).resolve()
    actual, directories = set(), set()
    for path in root.rglob("*"):
        if path.is_symlink():
            raise PacketError("Packet contains a symlink: " + str(path.relative_to(root)))
        if path.is_dir():
            directories.add(safe_relative(path.relative_to(root).as_posix()))
            continue
        if not path.is_file():
            raise PacketError("Packet contains a nonregular entry")
        actual.add(safe_relative(path.relative_to(root).as_posix()))
    expected = set(files) | {manifest_name}
    expected_directories = {str(parent) for name in expected for parent in PurePosixPath(name).parents if str(parent) != "."}
    if actual != expected:
        raise PacketError("Packet membership differs: missing=" + repr(sorted(expected-actual))
                          + "; undeclared=" + repr(sorted(actual-expected)))
    if directories != expected_directories:
        raise PacketError("Packet contains undeclared directories")
    for name, record in files.items():
        path = root / name
        if path.stat().st_size != record["size"] or sha(path) != record["sha256"]:
            raise PacketError("Packet file differs: " + name)


def zip_inventory(archive):
    files, seen, directories = {}, set(), set()
    for info in archive.infolist():
        if info.orig_filename != info.filename:
            raise PacketError("Archive filename was silently truncated")
        name = safe_relative(info.filename[:-1] if info.is_dir() else info.filename)
        if name in seen:
            raise PacketError("Duplicate archive member: " + name)
        seen.add(name)
        kind = stat.S_IFMT(info.external_attr >> 16)
        if kind not in (0, stat.S_IFDIR if info.is_dir() else stat.S_IFREG):
            raise PacketError("Archive links/special files are forbidden: " + name)
        if info.flag_bits & 1:
            raise PacketError("Encrypted archive member: " + name)
        if info.is_dir():
            if info.file_size != 0:
                raise PacketError("Archive directory contains bytes: " + name)
            directories.add(name)
            continue
        if info.file_size < 0 or info.file_size > MAX_FILE_BYTES:
            raise PacketError("Oversized archive member: " + name)
        files[name] = info
    for name in files:
        if any(str(parent) in files for parent in PurePosixPath(name).parents if str(parent) != "."):
            raise PacketError("Archive file/directory path collision: " + name)
    expected_directories = {str(parent) for name in files for parent in PurePosixPath(name).parents if str(parent) != "."}
    if directories - expected_directories:
        raise PacketError("Archive contains undeclared empty directories")
    return files


def verify_evidence(path, expected_members=None):
    with zipfile.ZipFile(path) as archive:
        actual = zip_inventory(archive)
        manifest_name = "EVIDENCE_MANIFEST.json"
        info = actual.get(manifest_name)
        if info is None or info.file_size > MAX_MANIFEST_BYTES:
            raise PacketError("Evidence manifest missing or oversized")
        files = manifest_files(strict_json(archive.read(info)), excluded=manifest_name)
        if set(actual) != set(files) | {manifest_name}:
            raise PacketError("Evidence archive membership differs from its manifest")
        if expected_members is not None and (type(expected_members) is not int or expected_members != len(actual)):
            raise PacketError("Identity evidence_members must count all regular ZIP members including its manifest")
        total = 0
        for name, record in files.items():
            info = actual[name]
            if info.file_size != record["size"]:
                raise PacketError("Evidence member size differs: " + name)
            digest, count = hashlib.sha256(), 0
            with archive.open(info) as stream:
                while chunk := stream.read(1 << 20):
                    count += len(chunk)
                    if count > record["size"]:
                        raise PacketError("Evidence member exceeds declared size: " + name)
                    digest.update(chunk)
            if count != record["size"] or digest.hexdigest() != record["sha256"]:
                raise PacketError("Evidence member differs: " + name)
            total += count
        return dict(members=len(actual), payload_members=len(files), payload_bytes=total), files


def encoded(value):
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def require_empty(path):
    path = Path(path).expanduser().absolute()
    if path.is_symlink() or path.exists() and (not path.is_dir() or any(path.iterdir())):
        raise PacketError("Destination must be absent or an empty real directory: " + str(path))
    path.mkdir(parents=True, exist_ok=True)
    return path.resolve()


def overlap(a, b):
    a, b = Path(a).resolve(), Path(b).resolve()
    return a.is_relative_to(b) or b.is_relative_to(a)


def git_environment():
    return dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_CONFIG_NOSYSTEM="1",
                GIT_CONFIG_GLOBAL=os.devnull)


def git(repo, *args):
    result = subprocess.run(["git", "-C", str(repo), *args], capture_output=True,
                            text=True, timeout=180, env=git_environment())
    if result.returncode:
        raise PacketError("Git command failed: " + " ".join(args) + "\n" + result.stderr[-3000:])
    return result.stdout.strip()


def git_blob(repo, commit, name):
    result = subprocess.run(["git", "-C", str(repo), "cat-file", "blob", commit + ":" + name],
                            capture_output=True, timeout=90, env=git_environment())
    if result.returncode:
        raise PacketError("Missing Git blob: " + commit + ":" + name)
    return result.stdout


def commit_id(value):
    if not isinstance(value, str) or re.fullmatch(r"[0-9a-f]{40}", value) is None:
        raise PacketError("Invalid full Git commit: " + repr(value))
    return value


def normalized_roots(frozen, cohort):
    """Normalize identities only; never rewrite the raw freeze or its paths."""
    spec = COHORTS[cohort]
    if not isinstance(frozen, dict) or frozen.get("schema") != spec["schema"]:
        raise PacketError("Unexpected frozen experiment schema: " + cohort)
    roots = frozen["roots"]
    if not isinstance(roots, dict) or any(not isinstance(value, dict) for value in roots.values()):
        raise PacketError("Invalid frozen source root records: " + cohort)
    if spec["kind"] == "arithmetic":
        if set(roots) != {"baseline", "candidate"}:
            raise PacketError("Arithmetic root inventory differs")
        result = {key: dict(commit=value["commit"], sources=value["source_manifest"], path=value["path"])
                  for key, value in roots.items()}
        result["harness"] = dict(commit=frozen["harness_root"]["commit"],
            path=frozen["harness_root"]["path"],
            sources={"benchmarks/external/" + name: digest for name, digest in frozen["harness"].items()})
    else:
        result = roots
    if set(result) != spec["roots"]:
        raise PacketError("Source root inventory differs: " + cohort)
    baseline = EXPECTED_BASELINE if spec["kind"] == "regression" else EXPECTED_HELD
    if result["baseline"]["commit"] != baseline:
        raise PacketError("Frozen baseline differs: " + cohort)
    if "held" in result and result["held"]["commit"] != EXPECTED_HELD:
        raise PacketError("Frozen held source differs: " + cohort)
    if spec["role"] == "discovery_first" and any(result[key]["commit"] != EXPECTED_FIRST_SOURCE for key in ("candidate", "harness")):
        raise PacketError("First-pass source/harness must remain the fixed discovery revision: " + cohort)
    for key, root in result.items():
        commit_id(root.get("commit"))
        if not isinstance(root.get("path"), str) or not Path(root["path"]).is_absolute():
            raise PacketError("Invalid original root path: " + cohort + ":" + key)
        if not isinstance(root.get("sources"), dict) or not root["sources"]:
            raise PacketError("Missing frozen source inventory: " + cohort + ":" + key)
        for name, digest in root["sources"].items():
            safe_relative(name)
            if not isinstance(digest, str) or re.fullmatch(r"[0-9a-f]{64}", digest) is None:
                raise PacketError("Invalid frozen source hash: " + name)
    return result


def cohort_binding(frozen, cohort, freeze_digest, analysis):
    roots = normalized_roots(frozen, cohort)
    if not isinstance(analysis, dict):
        raise PacketError("Campaign analysis must be an object: " + cohort)
    return dict(freeze_sha256=freeze_digest, role=COHORTS[cohort]["role"], kind=COHORTS[cohort]["kind"],
        candidate_commit=roots["candidate"]["commit"], harness_commit=roots["harness"]["commit"],
        source_commits={name: root["commit"] for name, root in sorted(roots.items())},
        reports=list(COHORTS[cohort]["reports"]),
        recorded_result={key: analysis.get(key) for key in
                         ("validity", "release", "fixed_work", "recorded_cells", "expected_cells",
                          "charged_s", "ceiling_s", "budget")})


def evidence_bindings(archive_path, files):
    bindings = {}
    with zipfile.ZipFile(archive_path) as archive:
        for cohort, spec in COHORTS.items():
            for name in ("FREEZE.json", "RECEIPTS.jsonl", *spec["reports"]):
                if cohort + "/" + name not in files:
                    raise PacketError("Missing campaign evidence: " + cohort + "/" + name)
            freeze_name, analysis_name = cohort + "/FREEZE.json", cohort + "/ANALYSIS.json"
            if max(files[freeze_name]["size"], files[analysis_name]["size"]) > MAX_MANIFEST_BYTES:
                raise PacketError("Oversized frozen design/analysis: " + cohort)
            frozen, analysis = strict_json(archive.read(freeze_name)), strict_json(archive.read(analysis_name))
            bindings[cohort] = cohort_binding(frozen, cohort, files[freeze_name]["sha256"], analysis)
        if "STAGING.json" not in files:
            raise PacketError("Missing explicit evidence selection inventory")
    return bindings


def omitted_source_commits(archive_path, files):
    if files["STAGING.json"]["size"] > MAX_MANIFEST_BYTES:
        raise PacketError("Oversized evidence selection record")
    with zipfile.ZipFile(archive_path) as archive:
        staging = strict_json(archive.read("STAGING.json"))
    if not isinstance(staging, dict) or staging.get("schema") != "PGM_QUERY_PROPERTIES_STAGING_13":
        raise PacketError("Wrong evidence selection schema")
    if not isinstance(staging.get("excluded"), list) or any(not isinstance(value, dict) for value in staging["excluded"]):
        raise PacketError("Invalid omitted-tree inventory")
    return sorted({commit_id(record["source_commit"]) for record in staging["excluded"]
                   if "source_commit" in record})


def qualification_binding(archive_path, files, label):
    if label not in {"qualification", "qualification_first"}:
        raise PacketError("Unknown qualification role")
    names = {name: label + "/qualification/" + name
             for name in ("SOURCE_COMMIT.txt", "QUALIFICATION.json", "WHEEL_SHA256.txt")}
    for name in names.values():
        if name not in files or files[name]["size"] > MAX_MANIFEST_BYTES:
            raise PacketError("Required qualification record is missing/oversized: " + name)
    with zipfile.ZipFile(archive_path) as archive:
        commit = commit_id(archive.read(names["SOURCE_COMMIT.txt"]).decode().strip())
        summary = strict_json(archive.read(names["QUALIFICATION.json"]))
        wheel_records = archive.read(names["WHEEL_SHA256.txt"]).decode().splitlines()
    if not isinstance(summary, dict) or summary.get("commit") != commit:
        raise PacketError("Qualification summary and source commit disagree")
    wheels = {}
    for line in wheel_records:
        parts = line.split(maxsplit=1)
        if len(parts) != 2 or re.fullmatch(r"[0-9a-f]{64}", parts[0]) is None:
            raise PacketError("Malformed qualified wheel hash")
        name = label + "/dist/" + Path(parts[1].strip()).name
        if name in wheels or name not in files or files[name]["sha256"] != parts[0]:
            raise PacketError("Qualified wheel archive differs: " + name)
        wheels[name] = parts[0]
    if not wheels:
        raise PacketError("No qualified wheel bytes were retained")
    role = "discovery_first" if label == "qualification_first" else "primary_final"
    if role == "discovery_first" and commit != EXPECTED_FIRST_QUALIFIED:
        raise PacketError("First-pass qualification must remain the fixed qualified revision")
    return dict(commit=commit, role=role, recorded_overall=summary.get("overall"), wheels=wheels,
                report_sha256=files[names["QUALIFICATION.json"]]["sha256"])


def validate_identity(identity):
    if not isinstance(identity, dict) or identity.get("schema") != "PGM_QUERY_PROPERTIES_PACKET_13":
        raise PacketError("Wrong packet identity schema")
    for name in ("baseline_commit", "held_commit", "qualified_commit", "qualified_first_commit", "delivery_commit"):
        commit_id(identity.get(name))
    if identity["baseline_commit"] != EXPECTED_BASELINE or identity["held_commit"] != EXPECTED_HELD:
        raise PacketError("Unexpected published/held prerequisite")
    for name in ("bundle_sha256", "evidence_sha256"):
        if not isinstance(identity.get(name), str) or re.fullmatch(r"[0-9a-f]{64}", identity[name]) is None:
            raise PacketError("Invalid content identity: " + name)
    if set(identity.get("cohorts", {})) != set(COHORTS):
        raise PacketError("Identity must declare three final campaigns and both immutable first-pass campaigns")
    if not isinstance(identity.get("omitted_checkout_commits"), list):
        raise PacketError("Missing inventory of checkout commits retained in the bundle")
    for commit in identity["omitted_checkout_commits"]:
        commit_id(commit)
    if not isinstance(identity.get("qualification"), dict) or identity["qualification"].get("commit") != identity["qualified_commit"]:
        raise PacketError("Qualified identity differs from retained qualification")
    if (identity["qualified_first_commit"] != EXPECTED_FIRST_QUALIFIED
            or not isinstance(identity.get("qualification_first"), dict)
            or identity["qualification_first"].get("commit") != EXPECTED_FIRST_QUALIFIED):
        raise PacketError("First-pass qualified identity differs from retained fixed qualification")
    for key, role in (("qualification", "primary_final"), ("qualification_first", "discovery_first")):
        if identity[key].get("role") != role:
            raise PacketError("Qualification role differs: " + key)
    for cohort, binding in identity["cohorts"].items():
        if not isinstance(binding, dict):
            raise PacketError("Invalid campaign binding: " + cohort)
        if any(binding.get(key) != COHORTS[cohort][key] for key in ("kind", "role")):
            raise PacketError("Campaign role/kind differs: " + cohort)
        for name in ("candidate_commit", "harness_commit"):
            commit_id(binding.get(name))
        if set(binding.get("source_commits", {})) != COHORTS[cohort]["roots"]:
            raise PacketError("Identity source roots differ: " + cohort)
        for value in binding["source_commits"].values():
            commit_id(value)
        if any(binding[key + "_commit"] != binding["source_commits"][key] for key in ("candidate", "harness")):
            raise PacketError("Campaign source identities disagree: " + cohort)
        if COHORTS[cohort]["role"] == "discovery_first" and any(binding[key + "_commit"] != EXPECTED_FIRST_SOURCE for key in ("candidate", "harness")):
            raise PacketError("First-pass source/harness identity differs: " + cohort)


def check_repo(repo, identity):
    validate_identity(identity)
    repo = Path(repo).resolve()
    delivery = identity["delivery_commit"]
    if git(repo, "rev-parse", "HEAD") != delivery or git(repo, "status", "--porcelain"):
        raise PacketError("Source checkout must be clean at the delivery commit")
    revisions = {identity[name] for name in ("baseline_commit", "held_commit", "qualified_commit", "qualified_first_commit")}
    revisions.update(identity["omitted_checkout_commits"])
    production_groups = {
        "primary_final": dict(reference_commit=delivery, commits={identity["qualified_commit"]}),
        "discovery_first": dict(reference_commit=EXPECTED_FIRST_SOURCE, commits={identity["qualified_first_commit"]}),
    }
    for cohort, binding in identity["cohorts"].items():
        revisions.update(binding["source_commits"].values())
        # The role comes from this tool's fixed declaration, never from a
        # packet-supplied waiver. Every primary remains equal to final delivery.
        production_groups[COHORTS[cohort]["role"]]["commits"].update(
            binding[key + "_commit"] for key in ("candidate", "harness"))
    for commit in sorted(revisions):
        git(repo, "merge-base", "--is-ancestor", commit, delivery)
    for role, group in production_groups.items():
        for commit in sorted(group["commits"]):
            if git(repo, "diff", "--name-only", commit, group["reference_commit"], "--", *PRODUCTION):
                raise PacketError("Qualified/scored production differs within " + role + ": " + commit)
        group["commits"] = sorted(group["commits"])
    return dict(head=delivery, clean=True, ancestor_commits=sorted(revisions),
                production_equal_groups=production_groups, production_paths=list(PRODUCTION))


def restore(packet, destination, identity):
    destination = require_empty(destination)
    git(destination, "init", "--quiet", "--template=")
    bundle = (packet / "pgm.bundle").resolve()
    # Empty Git object storage cannot satisfy missing bundle prerequisites.
    git(destination, "bundle", "verify", str(bundle))
    if git(destination, "bundle", "list-heads", str(bundle)).splitlines() != [identity["delivery_commit"] + " refs/heads/delivery"]:
        raise PacketError("Bundle must advertise exactly the declared delivery ref")
    git(destination, "fetch", "--no-tags", str(bundle), "refs/heads/delivery:refs/heads/review/query-properties13")
    git(destination, "checkout", "--quiet", "--detach", identity["delivery_commit"])
    return destination, check_repo(destination, identity)


def extract_evidence(archive_path, destination):
    destination = require_empty(destination)
    with zipfile.ZipFile(archive_path) as archive:
        for name, info in zip_inventory(archive).items():
            path = destination / name
            path.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as source, path.open("xb") as target:
                shutil.copyfileobj(source, target, 1 << 20)
    return destination


def original_absolute_paths(value):
    """Every absolute original path is deny-listed, including tools and inputs."""
    result = set()
    if isinstance(value, dict):
        for key, child in value.items():
            result.update(original_absolute_paths(key))
            result.update(original_absolute_paths(child))
    elif isinstance(value, list):
        for child in value:
            result.update(original_absolute_paths(child))
    elif isinstance(value, str) and value.startswith("/") and "\n" not in value:
        result.add(Path(value).resolve())
    return result


def analyze_worker(code, run, cohort, receipt):
    """Only frozen analysis and Git blob reads; no inference/native execution."""
    code, run, receipt = Path(code).resolve(), Path(run).resolve(), Path(receipt).resolve()
    frozen = json_file(run / "FREEZE.json")
    roots = normalized_roots(frozen, cohort)
    old_roots = {Path(root["path"]).resolve() for root in roots.values()}
    old_paths = old_roots | original_absolute_paths(frozen)
    if any(overlap(path, old) for path in (code, run) for old in old_roots):
        raise PacketError("Replay must be outside every creator source root")
    scripts = code / "benchmarks/external"
    hashes = frozen["harness"] if COHORTS[cohort]["kind"] == "arithmetic" else frozen["harness_files"]
    for name, digest in hashes.items():
        safe_relative(name)
        if Path(name).name != name or sha(scripts / name) != digest:
            raise PacketError("Frozen analyzer source differs: " + name)
    denied = []

    def guard(event, arguments):
        if event == "open" and arguments and isinstance(arguments[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(arguments[0])).resolve()
            if any(path.is_relative_to(old) for old in old_paths):
                denied.append(str(path))
                raise PermissionError("Original experiment path access is forbidden during replay")
        elif event == "subprocess.Popen":
            executable, argv = arguments[:2]
            if os.fsdecode(executable) != "git" or list(argv) != ["git", "-C", str(code), "cat-file", "--batch"]:
                raise PermissionError("Replay permits only Git blob reads, not native execution")
        elif event in {"os.system", "os.exec", "os.posix_spawn", "pty.spawn"}:
            raise PermissionError("Replay cannot execute an inference/native program")

    sys.addaudithook(guard)
    sys.dont_write_bytecode = True
    sys.path[:0] = [str(scripts), str(code / "src")]
    analyzer = importlib.import_module(COHORTS[cohort]["module"])
    if analyzer.REPO.resolve() != code:
        raise PacketError("Analyzer imported from another checkout")
    validation = importlib.import_module("analyze_query_performance9")
    if validation.runner.REPO.resolve() != code:
        raise PacketError("Validation imported from another checkout")
    status = analyzer.analyze(argparse.Namespace(run_dir=run))
    result = json_file(run / "ANALYSIS.json")
    objects = result.get("archive_identity", {})
    if COHORTS[cohort]["kind"] != "arithmetic":
        objects = objects.get("source_objects", {})
    if objects.get("status") != "CHECKED" or set(objects.get("roots", {})) != COHORTS[cohort]["roots"]:
        raise PacketError("Frozen source roots did not all authenticate")
    if denied:
        raise PacketError("Replay attempted reads from original experiment paths")
    # An analyzer's FAIL/INCOMPLETE is a scientific result. The worker exits zero
    # after faithfully producing it; the outer comparison preserves that result.
    record = dict(analysis_return_code=status, validity=result.get("validity"),
                  native_execution=False, original_path_reads=0, cohort=cohort, role=COHORTS[cohort]["role"],
                  authenticated_source_roots=objects)
    receipt.write_bytes(encoded(record))
    print(json.dumps(record, sort_keys=True))
    return 0


def replay(packet, destination, repo, identity, evidence_files):
    destination = require_empty(destination)
    protected_zip = sha(packet / "EVIDENCE.zip")
    evidence = extract_evidence(packet / "EVIDENCE.zip", destination / "evidence")
    environment = git_environment()
    environment.pop("PYTHONPATH", None)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    outcomes = {}
    for cohort, spec in COHORTS.items():
        expected = evidence / cohort
        work = destination / (cohort + "_analysis")
        shutil.copytree(expected, work)
        for name in spec["reports"]:
            (work / name).unlink()  # Stale copied reports cannot pass replay.
        # Cohorts may intentionally have different frozen harness revisions.
        code = destination / (cohort + "_source")
        # Clone the bundle itself: no alternates can silently retain a dependency
        # on the caller's existing checkout or its creator-side object database.
        git(destination, "clone", "--quiet", "--no-checkout", "--", str(packet / "pgm.bundle"), str(code))
        harness = identity["cohorts"][cohort]["harness_commit"]
        git(code, "checkout", "--quiet", "--detach", harness)
        worker_receipt = destination / (cohort + ".worker.json")
        command = [sys.executable, "-B", str(Path(__file__).resolve()), "_analyze",
                   str(code), str(work), cohort, str(worker_receipt)]
        with (destination / (cohort + ".stdout.log")).open("xb") as stdout, (destination / (cohort + ".stderr.log")).open("xb") as stderr:
            process = subprocess.run(command, stdout=stdout, stderr=stderr, cwd=destination,
                                     env=environment, timeout=1200)
        comparisons = {}
        for name in spec["reports"]:
            present = (work / name).is_file()
            comparisons[name] = dict(expected_sha256=sha(expected / name),
                replayed_sha256=sha(work / name) if present else None,
                identical=present and (expected / name).read_bytes() == (work / name).read_bytes())
        worker = json_file(worker_receipt) if worker_receipt.is_file() else None
        outcomes[cohort] = dict(worker_exit_code=process.returncode, worker=worker,
            frozen_harness_commit=harness, recorded_result=identity["cohorts"][cohort]["recorded_result"],
            reports=comparisons, replay_ok=process.returncode == 0 and worker is not None
            and all(value["identical"] for value in comparisons.values()))
        if git(code, "status", "--porcelain"):
            raise PacketError("Replay changed frozen analysis source: " + cohort)
    verify_directory(evidence, evidence_files, "EVIDENCE_MANIFEST.json")
    unchanged = protected_zip == sha(packet / "EVIDENCE.zip")
    check_repo(repo, identity)
    ok = unchanged and all(value["replay_ok"] for value in outcomes.values())
    result = dict(schema="PGM_QUERY_PROPERTIES_REPLAY_13", replay_ok=ok, cohorts=outcomes,
                  protected_evidence_unchanged=unchanged, native_execution=False,
                  limitation="Replay authenticates raw evidence and reproduces analysis; it does not rerun inference or imply acceptance.")
    (destination / "REPLAY_RECEIPT.json").write_bytes(encoded(result))
    if not ok:
        raise PacketError("Analysis replay differs; inspect REPLAY_RECEIPT.json and cohort logs")
    return result


def mapping(value):
    name, separator, source = value.partition("=")
    safe_relative(name)
    if not separator or not source:
        raise PacketError("Expected relative-name=source-path: " + value)
    path = Path(source).expanduser().absolute()
    if path.is_symlink() or not path.exists():
        raise PacketError("Missing or linked source: " + str(path))
    return name, path.resolve()


def regular_inventory(mappings, omissions):
    """Archive every selected file; disclose pruned checkouts/environments/caches."""
    files, excluded = {}, []
    seen_omissions = set()

    def visit(path, name, top=False):
        safe_relative(name)
        if name in omissions:
            if name.split("/")[0] in COHORTS:
                raise PacketError("Raw campaign evidence may not be omitted: " + name)
            excluded.append(dict(path=name, reason=omissions[name], source=str(path)))
            seen_omissions.add(name)
            return
        if path.is_symlink():
            raise PacketError("Evidence contains symlink outside an omitted tree: " + str(path))
        if path.is_dir():
            reason = None
            if not top and (path / ".git").exists():
                reason = "Source checkout; exact historical source belongs in the full Git bundle."
            elif not top and (path / "pyvenv.cfg").is_file():
                reason = "Regenerable Python environment; raw qualification outputs are retained separately."
            elif path.name in {"__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache"}:
                reason = "Regenerable language/test cache."
            if reason:
                if name.split("/")[0] in COHORTS:
                    raise PacketError("Unexpected source/environment/cache inside raw campaign: " + name)
                record = dict(path=name, reason=reason, source=str(path))
                if (path / ".git").exists():
                    if git(path, "status", "--porcelain"):
                        raise PacketError("Cannot omit a source checkout with uncommitted files: " + name)
                    record["source_commit"] = git(path, "rev-parse", "HEAD")
                excluded.append(record)
                return
            for child in sorted(path.iterdir()):
                visit(child, name + "/" + child.name)
        elif path.is_file():
            if name in files:
                raise PacketError("Duplicate selected destination: " + name)
            metadata = path.stat()
            if metadata.st_size > MAX_FILE_BYTES:
                raise PacketError("Oversized evidence file: " + name)
            files[name] = (path, (metadata.st_dev, metadata.st_ino, metadata.st_size, metadata.st_mtime_ns))
        else:
            raise PacketError("Special evidence entry: " + str(path))

    for name, path in sorted(mappings.items()):
        visit(path, name, top=True)
    if set(omissions) != seen_omissions:
        raise PacketError("Unused explicit omission: " + repr(sorted(set(omissions) - seen_omissions)))
    if sum(value[1][2] for value in files.values()) > MAX_TOTAL_BYTES:
        raise PacketError("Evidence selection exceeds bounded packet size")
    return files, excluded


def zip_info(name):
    info = zipfile.ZipInfo(safe_relative(name), date_time=ZIP_DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.create_system = 3
    info.external_attr = (stat.S_IFREG | 0o644) << 16
    return info


def stable_copy_to_zip(archive, name, source, expected_stamp):
    digest, size = hashlib.sha256(), 0
    descriptor = os.open(source, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        stamp = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
        if not stat.S_ISREG(before.st_mode) or stamp(before) != expected_stamp:
            raise PacketError("Evidence changed after inventory: " + name)
        with archive.open(zip_info(name), "w", force_zip64=True) as target:
            while chunk := stream.read(1 << 20):
                size += len(chunk)
                if size > before.st_size:
                    raise PacketError("Evidence grew while archiving: " + name)
                digest.update(chunk)
                target.write(chunk)
        if size != before.st_size or stamp(os.fstat(stream.fileno())) != expected_stamp or stamp(source.stat()) != expected_stamp:
            raise PacketError("Evidence changed while archiving: " + name)
    return dict(size=size, sha256=digest.hexdigest())


def make_evidence(mappings, omissions, output):
    inventory, excluded = regular_inventory(mappings, omissions)
    files = {}
    with zipfile.ZipFile(output, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=6, allowZip64=True) as archive:
        for name, (source, stamp) in sorted(inventory.items()):
            if name in {"EVIDENCE_MANIFEST.json", "STAGING.json"}:
                raise PacketError("Reserved evidence member: " + name)
            files[name] = stable_copy_to_zip(archive, name, source, stamp)
        # A new file, removed file, or changed stamp during archive creation is
        # a failure, including a newly arrived first outcome or receipt.
        after, after_excluded = regular_inventory(mappings, omissions)
        if after != inventory or after_excluded != excluded:
            raise PacketError("Evidence selection changed while archiving")
        selection = dict(schema="PGM_QUERY_PROPERTIES_STAGING_13",
            sources={name: str(source) for name, source in sorted(mappings.items())},
            excluded=excluded, selected_files=len(inventory),
            selection_policy="Every regular selected file is retained. Pruned source checkouts, environments and caches are disclosed; no campaign member is pruned.")
        payload = encoded(selection)
        archive.writestr(zip_info("STAGING.json"), payload)
        files["STAGING.json"] = dict(size=len(payload), sha256=hashlib.sha256(payload).hexdigest())
        manifest = dict(schema="PGM_QUERY_PROPERTIES_EVIDENCE_13", files=files)
        manifest_files(manifest, excluded="EVIDENCE_MANIFEST.json")
        payload = encoded(manifest)
        if len(payload) > MAX_MANIFEST_BYTES:
            raise PacketError("Evidence manifest is too large")
        archive.writestr(zip_info("EVIDENCE_MANIFEST.json"), payload)
    summary, actual = verify_evidence(output, len(files) + 1)
    if actual != files:
        raise PacketError("Archived evidence differs from frozen inventory")
    return summary, files


def make_bundle(repo, delivery, destination):
    # Only the disposable clone gains a new ref. Creator refs are untouched.
    with tempfile.TemporaryDirectory(prefix="pgm-properties13-bundle-") as scratch:
        scratch = Path(scratch)
        bare, empty = scratch / "source.git", scratch / "empty"
        empty.mkdir()
        git(scratch, "clone", "--quiet", "--bare", "--shared", "--", str(repo), str(bare))
        git(bare, "update-ref", "refs/heads/delivery", delivery)
        git(bare, "bundle", "create", str(destination), "refs/heads/delivery")
        git(empty, "init", "--quiet", "--template=")
        git(empty, "bundle", "verify", str(destination))
        if git(empty, "bundle", "list-heads", str(destination)).splitlines() != [delivery + " refs/heads/delivery"]:
            raise PacketError("Bundle contains unexpected refs")


def verify(packet):
    packet = Path(packet).resolve()
    files = manifest_files(json_file(packet / "MANIFEST.json"), excluded="MANIFEST.json")
    if not REQUIRED_FILES <= set(files):
        raise PacketError("Required packet files are missing")
    verify_directory(packet, files, "MANIFEST.json")
    identity = json_file(packet / "IDENTITY.json")
    validate_identity(identity)
    for name, field in (("pgm.bundle", "bundle_sha256"), ("EVIDENCE.zip", "evidence_sha256")):
        if files[name]["sha256"] != identity[field]:
            raise PacketError("Identity hash differs: " + name)
    evidence, evidence_files = verify_evidence(packet / "EVIDENCE.zip", identity["evidence_members"])
    if evidence_bindings(packet / "EVIDENCE.zip", evidence_files) != identity["cohorts"]:
        raise PacketError("Identity differs from raw frozen campaign records")
    if omitted_source_commits(packet / "EVIDENCE.zip", evidence_files) != identity["omitted_checkout_commits"]:
        raise PacketError("Identity differs from omitted checkout source inventory")
    for label in ("qualification", "qualification_first"):
        if qualification_binding(packet / "EVIDENCE.zip", evidence_files, label) != identity[label]:
            raise PacketError("Identity differs from qualified source and wheel records: " + label)
    return identity, evidence_files, dict(verified=True, evidence=evidence,
        recorded_results={name: binding["recorded_result"] for name, binding in identity["cohorts"].items()},
        limitation="Byte integrity only until restore and independent analysis replay are requested.")


def build(args):
    repo = args.repo.expanduser().resolve()
    delivery, qualified = commit_id(args.delivery), commit_id(args.qualified)
    mappings = dict(mapping(value) for value in args.evidence)
    if len(mappings) != len(args.evidence) or not REQUIRED_EVIDENCE <= set(mappings):
        raise PacketError("Supply unique evidence labels including: " + ", ".join(sorted(REQUIRED_EVIDENCE)))
    documents = dict(mapping(value) for value in args.document)
    if len(documents) != len(args.document) or any("/" in name or name in REQUIRED_FILES | {"MANIFEST.json"} for name in documents):
        raise PacketError("Documents must use unique unreserved top-level filenames")
    omissions = {}
    for value in args.omit:
        name, separator, reason = value.partition("=")
        safe_relative(name)
        if not separator or not reason.strip() or name in omissions:
            raise PacketError("Omissions require unique evidence-relative-path=reason")
        omissions[name] = reason
    output = args.output.expanduser().absolute()
    if any(overlap(output, path) for path in (repo, *mappings.values(), *documents.values())):
        raise PacketError("Output must not overlap code, selected evidence or documents")
    if git(repo, "rev-parse", "HEAD") != delivery or git(repo, "status", "--porcelain"):
        raise PacketError("Build requires a clean checkout at the delivery commit")
    script = git_blob(repo, delivery, "benchmarks/external/packet13.py")
    if script != Path(__file__).read_bytes():
        raise PacketError("Packet tool must match the committed delivery version")
    output = require_empty(output)
    before_refs = git(repo, "show-ref")
    (output / "PACKET13.py").write_bytes(script)
    for name, source in documents.items():
        if not source.is_file():
            raise PacketError("Document must be a regular file: " + name)
        shutil.copyfile(source, output / name)
    evidence, evidence_files = make_evidence(mappings, omissions, output / "EVIDENCE.zip")
    bindings = evidence_bindings(output / "EVIDENCE.zip", evidence_files)
    identity = dict(schema="PGM_QUERY_PROPERTIES_PACKET_13", baseline_commit=EXPECTED_BASELINE,
        held_commit=EXPECTED_HELD, qualified_commit=qualified,
        qualified_first_commit=EXPECTED_FIRST_QUALIFIED, delivery_commit=delivery,
        bundle_sha256="0" * 64, evidence_sha256=sha(output / "EVIDENCE.zip"),
        evidence_members=evidence["members"], cohorts=bindings,
        qualification=qualification_binding(output / "EVIDENCE.zip", evidence_files, "qualification"),
        qualification_first=qualification_binding(output / "EVIDENCE.zip", evidence_files, "qualification_first"),
        omitted_checkout_commits=omitted_source_commits(output / "EVIDENCE.zip", evidence_files))
    validate_identity(identity)
    source = check_repo(repo, identity)
    make_bundle(repo, delivery, output / "pgm.bundle")
    identity["bundle_sha256"] = sha(output / "pgm.bundle")
    (output / "IDENTITY.json").write_bytes(encoded(identity))
    readme = """# PGM query properties round13 review packet

Check the outer archive against its independently supplied SHA256 before running
code from this packet. Python 3.11+ and Git are required; analysis dependencies
used by the frozen analyzers must be installed. No numerical execution occurs.

From this directory, with fresh destination paths outside the packet:

```sh
python PACKET13.py verify . --restore ../restored-pgm --replay-dir ../replayed-evidence --receipt ../packet-verification.json
```

The self-contained Git bundle includes full ancestor history. IDENTITY.json lists
qualified, final, and each campaign's candidate and harness revisions separately.
The three primary_final candidates/harnesses and their qualification must have production
identical to final delivery. The two required discovery_first campaigns retain
source 870cf843b11f3f166366f0c9c2a863660cb374b0 and the separate qualification at
b963eb5e8ef54ddc101918d03c1e8658b1ae10bc, whose production must equal that first
source. First and final sources may differ; both remain ancestors in the bundle.
No primary comparison receives this exception. Replay checks each frozen source
closure from Git blobs and runs all five exact frozen analyzers independently.

EVIDENCE.zip contains all selected raw files, exact membership hashes, and a
STAGING.json record of selections and omitted reproducible trees. Every first
outcome in the selected campaign directories is retained; no campaign files are
pruned. Protected evidence is never overwritten. Derived reports are regenerated
in copies and compared byte for byte. Original experiment paths are forbidden,
and inference/native execution is forbidden during replay.

Successful packet verification/replay is not a successful benchmark result.
Recorded FAIL/INCOMPLETE results and ceilings remain visible in IDENTITY.json,
raw reports, and the replay receipt. This packet does not promote a release.
"""
    (output / "README.md").write_text(readme)
    manifest = dict(schema="PGM_QUERY_PROPERTIES_MANIFEST_13", files={
        path.name: dict(size=path.stat().st_size, sha256=sha(path))
        for path in sorted(output.iterdir())})
    (output / "MANIFEST.json").write_bytes(encoded(manifest))
    verify(output)
    check_repo(repo, identity)
    if git(repo, "show-ref") != before_refs:
        raise PacketError("Creator Git refs changed during packaging")
    return dict(packet=str(output), identity=identity, source=source, evidence=evidence)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["_analyze"]:
        if len(argv) != 5 or argv[3] not in COHORTS:
            raise PacketError("Invalid internal analysis invocation")
        return analyze_worker(argv[1], argv[2], argv[3], argv[4])
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="action", required=True)
    pack = subparsers.add_parser("build")
    pack.add_argument("--repo", type=Path, required=True)
    pack.add_argument("--delivery", required=True)
    pack.add_argument("--qualified", required=True)
    pack.add_argument("--evidence", action="append", required=True, help="label=path; repeat for every raw evidence source")
    pack.add_argument("--document", action="append", default=[], help="filename=path; optional review documents")
    pack.add_argument("--omit", action="append", default=[], help="evidence-relative-path=reason; forbidden within campaigns")
    pack.add_argument("--output", type=Path, required=True)
    check = subparsers.add_parser("verify")
    check.add_argument("packet", nargs="?", type=Path, default=Path(__file__).resolve().parent)
    check.add_argument("--restore", type=Path)
    check.add_argument("--repo", type=Path)
    check.add_argument("--replay-dir", type=Path)
    check.add_argument("--receipt", type=Path)
    args = parser.parse_args(argv)
    if args.action == "build":
        print(json.dumps(build(args), sort_keys=True))
        return 0
    if args.restore and args.repo or args.replay_dir and not (args.restore or args.repo):
        parser.error("Choose restore or existing repo; replay requires one of them")
    packet = args.packet.expanduser().resolve()
    outputs = [path.expanduser().resolve() for path in (args.restore, args.replay_dir, args.receipt) if path]
    if any(overlap(packet, path) for path in outputs) or any(overlap(a, b) for i, a in enumerate(outputs) for b in outputs[i + 1:]):
        parser.error("Packet, restore, replay and receipt destinations must not overlap")
    if args.repo and any(overlap(args.repo, path) for path in (packet, *outputs)):
        parser.error("Existing source must not overlap packet or outputs")
    if args.receipt and (args.receipt.is_symlink() or args.receipt.exists()):
        parser.error("Receipt destination must not already exist")
    result = dict(verified=False)
    try:
        identity, evidence_files, result = verify(packet)
        repo = args.repo.expanduser().resolve() if args.repo else None
        if args.restore:
            repo, result["source"] = restore(packet, args.restore, identity)
        elif repo:
            result["source"] = check_repo(repo, identity)
        if args.replay_dir:
            result["replay"] = replay(packet, args.replay_dir, repo, identity, evidence_files)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (ValueError, OSError, subprocess.SubprocessError, zipfile.BadZipFile, KeyError, TypeError) as error:
        result.update(verified=False, error=str(error))
        print(json.dumps(result, sort_keys=True), file=sys.stderr)
        return 1
    finally:
        if args.receipt:
            args.receipt.parent.mkdir(parents=True, exist_ok=True)
            with args.receipt.open("xb") as stream:
                stream.write(encoded(result))


if __name__ == "__main__":
    raise SystemExit(main())


