"""Exercise the real qualification driver without running inference or builds."""
import json
import os
from pathlib import Path
import subprocess
import sys
import textwrap

ROOT = Path(__file__).resolve().parents[1]
DRIVER = ROOT / "tests/qualification/qualify.sh"


def run_stubbed_qualification(tmp_path, *, fail_baseline=False, explicit_reference=False):
    baseline = tmp_path / "baseline checkout"
    baseline.mkdir()
    candidate_cache = tmp_path / "candidate cache"
    target = candidate_cache / "structural/libstream_kernel.so"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"candidate native bytes")
    events = tmp_path / "events.jsonl"
    stub = tmp_path / "external_python"
    stub.write_text("#!" + sys.executable + "\n" + textwrap.dedent(r'''
        import json, os, pathlib, sys, zipfile
        args = sys.argv[1:]
        def write(path, data):
            path = pathlib.Path(path)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data))
        if args[0] == "-":
            body = sys.stdin.read()
            if len(args) == 3:
                pathlib.Path(args[2]).mkdir()  # replace the wheel-source copy only
            else:
                # Execute the driver's real final verdict logic, not a stub verdict.
                sys.argv = args
                exec(compile(body, "<qualification-verdict>", "exec"), {"__name__": "__main__"})
            raise SystemExit(0)
        baseline = pathlib.Path.cwd() == pathlib.Path(os.environ["PGM_BASELINE_ROOT"])
        cache = pathlib.Path(os.environ["PGM_NATIVE_CACHE"])
        with open(os.environ["QUALIFY_STUB_EVENTS"], "a") as stream:
            stream.write(json.dumps(dict(args=args, baseline=baseline, cwd=str(pathlib.Path.cwd()),
                cache=str(cache), pythonpath=os.environ.get("PYTHONPATH"))) + "\n")
        if args[:3] == ["-m", "pgm.runtime.build", "--h4"]:
            if baseline and os.environ.get("QUALIFY_STUB_FAIL_BASELINE") == "1":
                raise SystemExit(9)
            path = cache / "structural/libstream_kernel.so"
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"baseline native bytes" if baseline else b"candidate native bytes")
        elif args[0].endswith("generate_reference.py"):
            if baseline:
                # Simulate the baseline's source-aware native build/load. This
                # would overwrite candidate bytes under the original driver.
                path = cache / "structural/libstream_kernel.so"
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"baseline native bytes")
            write(args[1], {"fixture": "same"})
        elif args[0].endswith("compare.py"):
            if not pathlib.Path(args[1]).is_file() or not pathlib.Path(args[3]).is_file():
                raise SystemExit(1)
            write(args[args.index("--report") + 1], {"verdict": "IDENTICAL"})
        elif args[:2] == ["-m", "research.campaigns.hp.check_dgp10"]:
            write(args[-1], {"all_ok": True, "n_ok": 1, "n": 1})
        elif args[:2] == ["-m", "research.campaigns.hp.dgp10_oracle"]:
            write(args[-1], {"all_ok": True, "gate": "PASS", "models": {}, "nonvacuous_models": []})
        elif args[0].endswith("run_inherited_controls.py"):
            write(args[1], {"counts": {"PORTABLE": 1, "BLOCKED": 0}, "classification": "stub"})
        elif args[:2] == ["-m", "pytest"]:
            print("1 passed in 0.01s")
        elif args[:2] == ["-m", "build"]:
            out = pathlib.Path(args[args.index("--outdir") + 1])
            out.mkdir()
            with zipfile.ZipFile(out / "stub.whl", "w", compression=zipfile.ZIP_STORED) as wheel:
                wheel.writestr("STUB", "not a scientific build")
        elif args[0].endswith("clean_wheel_relocation_test.py"):
            write(pathlib.Path(args[2]) / "clean_wheel_relocation.json", {"verdict": "PASS", "failures": []})
        else:
            raise AssertionError("unexpected qualification command: " + repr(args))
    '''))
    stub.chmod(0o755)
    env = dict(os.environ, PGM_BASELINE_ROOT=str(baseline), PGM_NATIVE_CACHE=str(candidate_cache),
               QUALIFY_STUB_EVENTS=str(events), QUALIFY_STUB_FAIL_BASELINE="1" if fail_baseline else "0")
    env.pop("PARITY_REFERENCE", None)
    if explicit_reference:
        reference = tmp_path / "explicit reference.json"
        reference.write_text('{"fixture": "same"}')
        env["PARITY_REFERENCE"] = str(reference)
    # A relative scratch path with spaces must survive both directory changes.
    scratch = "qualification scratch"
    result = subprocess.run(["sh", str(DRIVER), str(stub), str(stub), scratch],
                            cwd=tmp_path, env=env, text=True, capture_output=True, timeout=30)
    output = tmp_path / scratch
    report = json.loads((output / "qualification/QUALIFICATION.json").read_text())
    observed = [json.loads(line) for line in events.read_text().splitlines()]
    assert target.read_bytes() == b"candidate native bytes"
    assert all(e["cache"] == str(candidate_cache) for e in observed if not e["baseline"])
    return result, report, observed, output, candidate_cache


def test_baseline_setup_and_parity_share_an_isolated_cache(tmp_path):
    result, report, events, output, candidate = run_stubbed_qualification(tmp_path)
    assert result.returncode == 0, result.stdout + result.stderr
    assert report["overall"] == "PASS"
    baseline = [e for e in events if e["baseline"]]
    assert len(baseline) == 2
    setup, parity = baseline
    assert setup["args"] == ["-m", "pgm.runtime.build", "--h4"]
    assert parity["args"][0] == "tests/parity/generate_reference.py"
    cache = Path(setup["cache"])
    assert cache.is_absolute() and cache.parent == output and cache != candidate
    assert parity["cache"] == str(cache)
    assert setup["pythonpath"] == parity["pythonpath"]
    assert setup["pythonpath"].split(os.pathsep)[0] == str(Path(setup["cwd"]) / "src")
    assert (output / "qualification/BASELINE_NATIVE_CACHE.txt").read_text().strip() == str(cache)
    assert (cache / "structural/libstream_kernel.so").read_bytes() == b"baseline native bytes"
    for step in ("02a_baseline_native_setup", "02b_baseline_generate"):
        assert step in report["required_steps"] and report["required_exit_codes"][step] == 0


def test_failed_baseline_setup_skips_parity_and_fails_the_actual_verdict(tmp_path):
    result, report, events, output, candidate = run_stubbed_qualification(tmp_path, fail_baseline=True)
    assert result.returncode == 1 and report["overall"] == "FAIL"
    baseline = [e for e in events if e["baseline"]]
    assert len(baseline) == 1 and baseline[0]["args"] == ["-m", "pgm.runtime.build", "--h4"]
    assert report["required_exit_codes"]["02a_baseline_native_setup"] == 9
    assert report["required_exit_codes"]["02b_baseline_generate"] is None
    assert {"02a_baseline_native_setup", "02b_baseline_generate"} <= set(report["failed"]["required_steps"])
    assert not (output / "parity_baseline.json").exists()


def test_explicit_reference_creates_no_baseline_cache_or_process(tmp_path):
    result, report, events, output, candidate = run_stubbed_qualification(tmp_path, explicit_reference=True)
    assert result.returncode == 0 and report["overall"] == "PASS"
    assert not any(e["baseline"] for e in events)
    assert not list(output.glob("native-baseline-*"))
    assert not (output / "qualification/BASELINE_NATIVE_CACHE.txt").exists()
    assert not any(step.startswith(("02a_", "02b_")) for step in report["required_steps"])
