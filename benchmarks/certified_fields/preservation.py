"""Installed automatic pgm.infer and CLI preservation. See preservation.md."""
from __future__ import annotations

import argparse
from collections import Counter
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tarfile
import time
import zipfile


BASE = "65fb22985d6adbca9393b437beb84330742b20db"
HERE = Path(__file__).resolve()
REPO = HERE.parents[2]
ARCHIVES = {
    "PGM_FM35_COMPLETE_EVIDENCE.tar.xz": "fe25983e33c9c86bd9deced83ee6458f1989b636ea7308af8115f64a60141f38",
    "PGM_FM41_COMPLETE_EVIDENCE.tar.xz": "5fbc77f8a8d00885547b1c190ddd928606274fbad348bd34617444b0eff487ed",
    "PGM_principled_adaptation20_EVIDENCE.zip": "517e9898a823c66d62328ff65b0a9b74b183eabbf8a1c6f16b47c8927b570981",
    "PGM_merge_closeout22_EVIDENCE.zip": "98391bc9439f7d43ed48ad96acf1573e45e419056185c185a43c553d36bc46cc",
}
PANELS = ("fm35", "anchors", "continuation")
RANK = {"EXACT": 0, "DETERMINISTIC": 1, "PAC": 2}


def sha(p):
    with Path(p).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(p):
    return json.loads(Path(p).read_bytes())


def save(p, data):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n")


def files(root):
    return {str(p.relative_to(root)): sha(p) for p in sorted(root.rglob("*"))
            if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"}


def check(test, reason):
    if not test:
        raise ValueError(reason)


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO, text=True).strip()


def prepare(a):
    """Restore only request data and independent references, never archived code."""
    src, dst = a.archives, a.inputs
    for filename, digest in ARCHIVES.items():
        check(sha(src / filename) == digest, filename)
    dst.mkdir(parents=True, exist_ok=False)
    # Sequential tar traversal avoids long seeks through the xz streams.
    roots = ("FM35/final/inputs/", "FM35/final/FREEZE.json", "FM35/final/INVENTORY.json",
             "fm41/inputs/", "fm41/documentation/difficulty41/fixtures/",
             "fm41/documentation/difficulty41/INVENTORY.json", "fm41/runs/REF-B22-P3-K8/result.json")
    for filename in list(ARCHIVES)[:2]:
        with tarfile.open(src / filename, "r|xz") as tar:
            for member in tar:
                if (member.name.startswith(roots) or
                        member.name.startswith("fm41/history/") and member.name.endswith(".reference.json")):
                    if member.isfile():
                        path = dst / member.name
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_bytes(tar.extractfile(member).read())
    original = dst / "FM35/final"
    check(sha(original / "INVENTORY.json") ==
          "c6ab73e8a9e1913c0b4100cd3505d3e32faf0b2496495ef164c80f1f44e11906", "FM35 inventory")
    inv = read(original / "INVENTORY.json")
    tasks = []
    for job in read(original / "FREEZE.json")["jobs"]:
        if job["group"] not in ("preservation", "panel") or job["kind"] == "replay":
            continue
        t = inv[job["group"]][job["index"]]
        inputs = original / "inputs"
        ref = inputs / Path(t["reference"]).name
        check(sha(ref) == t["reference_sha256"], ref)
        if job["group"] == "panel":
            check(read(inputs / Path(t["query_file"]).name) == t["queries"], "FM35 query bytes")
        tasks.append(dict(job, lane="fm35", name=t["name"], scope=t["scope"], binding=t["binding"],
                          model=str((inputs / Path(t["model"]).name).relative_to(dst)),
                          reference=str(ref.relative_to(dst)), queries=t["queries"],
                          mode=t["mode"], epsilon=t["epsilon"], delta=t["delta"]))
    check(len(tasks) == 544, "FM35 public inventory")

    inventory = dst / "fm41/documentation/difficulty41/INVENTORY.json"
    check(sha(inventory) == sha(REPO / "documentation/difficulty41/INVENTORY.json"), "FM41 inventory")
    latest = REPO / "documentation/confirmation42/INVENTORY.json"
    anchors = [t for t in read(inventory)["evaluation"] if t["arm"] == "anchor"]
    # FM42 repeats each ordinary witness three times to test *pricing*. These
    # preservation pairs take the two unique ordinary contracts, once each.
    anchors.extend(t for t in read(latest)["evaluation"] if t["arm"] == "primary" and t["repetition"] == 1)
    check(len(anchors) == 10, "FM41/42 ordinary anchors")
    for i, t in enumerate(anchors):
        inputs = dst / "fm41/inputs"
        ref = dst / "fm41/history" / (t["id"] + ".reference.json")
        if t["family"] == "bipartite":
            inputs = inventory.parent / "fixtures"
            ref = (dst / "fm41/history" / (t["case"] + ".reference.json") if i < 8
                   else dst / "fm41/runs/REF-B22-P3-K8/result.json")
        queries = read(inputs / t["query"])
        check(sha(inputs / t["query"]) == t["query_sha256"] and len(queries) == t["requested"], t["id"])
        for arm in (("base", "candidate") if i % 2 == 0 else ("candidate", "base")):
            tasks.append(dict(id=t["id"] + "-" + arm, group="fm41" if i < 8 else "fm42", lane="anchors",
                              arm=arm, name=t["request_id"], rep=1, scope=t["scope"], kind="public",
                              seed=t["seed"], internal=t["inner"], outer=t["outer"], binding=t["binding"],
                              model=str((inputs / t["model"]).relative_to(dst)), reference=str(ref.relative_to(dst)),
                              queries=queries, mode=t["mode"], epsilon=t["epsilon"], delta=t["delta"]))

    data, campaign = list(ARCHIVES)[2:]
    with zipfile.ZipFile(src / campaign) as z:
        raw = z.read("benchmark-final1/FREEZE.json")
    old = dst / "round22"
    old.mkdir()
    (old / "FREEZE.json").write_bytes(raw)
    freeze = json.loads(raw)
    with zipfile.ZipFile(src / data) as z:
        for job in freeze["jobs"]:
            t = freeze["tasks"][job["task"]]
            short = t.get("outer_seconds") == 2
            if not short and t["name"] not in ("1aie", "1jer", "1npl"):
                continue
            if job["arm"] not in ("BASELINE", "CANDIDATE"):
                continue
            model = old / Path(t["model"]).name
            for key in ("model", "evidence"):
                path = old / Path(t[key]).name
                path.write_bytes(z.read("reproduction/bound-inputs/" + path.name))
            outer = t.get("outer_seconds", 20)
            tasks.append(dict(id="r22-" + job["id"], group="short" if short else "partial",
                              lane="continuation", arm="base" if job["arm"] == "BASELINE" else "candidate",
                              name=t["name"], rep=job["replicate"], scope=t.get("profile", "all"),
                              kind="cli", seed=job["seed"], internal=outer - .5, outer=outer,
                              binding={key: t[key] for key in ("model_sha256", "evidence_sha256")},
                              model=str(model.relative_to(dst)), reference=None, queries=t.get("queries"),
                              mode=t.get("mode", "auto"), epsilon=t.get("epsilon", "1/200"),
                              delta=t.get("delta", "1/1000000")))
    check(len(tasks) == 616 and len({t["id"] for t in tasks}) == len(tasks), "launch count/identity")
    for i in range(0, len(tasks), 2):
        x, y = tasks[i:i + 2]
        check({x["arm"], y["arm"]} == {"base", "candidate"} and
              all(x[k] == y[k] for k in x if k not in ("arm", "id")), "paired contract")
        model = dst / x["model"]
        check(sha(model) == x["binding"]["model_sha256"] and
              sha(str(model) + ".evid") == x["binding"]["evidence_sha256"], x["name"])
        if x["reference"]:
            check((dst / x["reference"]).is_file(), x["reference"])
        for item in (x, y):
            item["pair"] = i // 2
            item["memory_mib"] = 3072
    save(dst / "requests.json", tasks)
    save(dst / "origins.json", dict(archives=ARCHIVES, FM42=sha(latest), files=files(dst)))
    print("Prepared", len(tasks), "requests", sha(dst / "requests.json"))


ORIGINS = "bb174b2301ceb6c58139f38c9a6804906d75aa6dc1b7aa074f54077424ee06d5"
ISOLATION = """
import importlib.util, json, sys, pgm
assert importlib.util.find_spec("research") is None
assert importlib.util.find_spec("benchmarks") is None
print(json.dumps(dict(package=pgm.__file__, version=sys.version, paths=sys.path)))
"""
OWNER = "from pgm.runtime import supervise; supervise.GRACE_S = 0; supervise.main()"
PUBLIC = """
import importlib.util, json, pgm, sys, time
from pathlib import Path
assert importlib.util.find_spec("research") is None
assert importlib.util.find_spec("benchmarks") is None
task = json.loads(Path("task.json").read_bytes())
start = time.monotonic()
solved = pgm.infer(task["path"], queries=task["queries"], epsilon=task["epsilon"],
                   delta=task["delta"], mode=task["mode"], budget=task["internal"],
                   memory_mib=task["memory_mib"], seed=task["seed"])
end = time.monotonic()
Path("result.json").write_text(json.dumps(solved.to_dict(), sort_keys=True, indent=2) + "\\n")
Path("probe.json").write_text(json.dumps(dict(package=pgm.__file__, api_call_s=end-start)))
"""
ENV_KEYS = ("CC", "CXX", "LD_LIBRARY_PATH", "DYLD_LIBRARY_PATH", "CPATH", "LIBRARY_PATH",
            "PGM_NATIVE_CACHE", "OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
            "NUMEXPR_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")


def environment():
    env = {k: v for k, v in os.environ.items() if k not in
           ("PYTHONPATH", "PYTHONHOME", "GBIDI_OWNER_DIR", "GBIDI_PARENT_JID",
            "PGM_WORK_LEDGER_DIR", "PGM_WORK_SOURCE", "PYTHONOPTIMIZE")}
    env["PYTHONNOUSERSITE"] = "1"
    for k in ENV_KEYS:
        if k.endswith("_THREADS"):
            env[k] = "1"
    env["PGM_NATIVE_CACHE"] = str(Path(env["PGM_NATIVE_CACHE"]).resolve())
    return env


def installation(commit, python, cwd):
    # Retain the venv spelling of the interpreter symlink.
    python = str(python.absolute())
    data = json.loads(subprocess.check_output([python, "-I", "-c", ISOLATION], cwd=cwd, env=environment()))
    root = Path(data["package"]).resolve().parent
    check(not root.is_relative_to(REPO), "package must be installed outside the checkout")
    entries = files(root)
    blobs = {}
    for line in git("ls-tree", "-r", commit, "--", "src/pgm").splitlines():
        meta, name = line.split("\t", 1)
        blobs[name.removeprefix("src/pgm/")] = meta.split()[-1]
    for name in entries:
        content = (root / name).read_bytes()
        actual = hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()
        check(actual == blobs.get(name), "installation mismatch " + name)
    check(all(n in entries for n in blobs if n.endswith((".py", ".cpp", ".c", ".hpp"))),
          "missing installed source")
    return dict(data, python=python, python_sha256=sha(python), commit=commit, installed=entries,
                root_tree=git("rev-parse", commit + "^{tree}"), src=git("rev-parse", commit + ":src"),
                tests=git("rev-parse", commit + ":tests"))


def check_inputs(inputs):
    check(sha(inputs / "origins.json") == ORIGINS, "wrong preparation record")
    for name, digest in read(inputs / "origins.json")["files"].items():
        check(sha(inputs / name) == digest, name)


def freeze(a):
    check_inputs(a.inputs)
    check(not a.out.is_relative_to(REPO) and not a.inputs.is_relative_to(REPO), "use external directories")
    check(git("status", "--porcelain") == "", "candidate must be committed and clean")
    a.out.mkdir(parents=True, exist_ok=False)
    cpus = list(map(int, a.cpus.split(","))) if a.cpus else []
    if cpus:
        check(len(cpus) == len(set(cpus)) == len(PANELS) and set(cpus) <= os.sched_getaffinity(0),
              "use three distinct available logical CPUs, one per serial panel")
    env = environment()
    cache = files(Path(env["PGM_NATIVE_CACHE"]))
    check(cache, "prebuild native cache first")
    frozen = dict(schema="certified-fields-preservation/1", timestamp=time.time(), harness=sha(HERE),
                  protocol=sha(HERE.with_suffix(".md")), origins=ORIGINS, inputs=str(a.inputs),
                  requests_sha256=sha(a.inputs / "requests.json"), panel_order=PANELS, cpus=cpus,
                  base=installation(BASE, a.base, a.out),
                  candidate=installation(git("rev-parse", "HEAD"), a.candidate, a.out),
                  environment={k: env[k] for k in ENV_KEYS if k in env}, native=cache,
                  schedule=[j["id"] for j in read(a.inputs / "requests.json")])
    save(a.out / "FREEZE.json", frozen)
    print("FREEZE", sha(a.out / "FREEZE.json"), "launches", len(frozen["schedule"]), flush=True)


def attest(a, cfg):
    check(sha(HERE) == cfg["harness"] and sha(HERE.with_suffix(".md")) == cfg["protocol"], "harness changed")
    env = environment()
    check({k: env[k] for k in ENV_KEYS if k in env} == cfg["environment"], "environment changed")
    check(files(Path(env["PGM_NATIVE_CACHE"])) == cfg["native"], "native cache changed")
    for arm in ("base", "candidate"):
        d = cfg[arm]
        check(files(Path(d["package"]).parent) == d["installed"] and sha(d["python"]) == d["python_sha256"],
              arm + " installation changed")
    check_inputs(Path(cfg["inputs"]))


def child_cpu():
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    return usage.ru_utime + usage.ru_stime


def execute(out, job, cfg, env, spent):
    directory = out / "runs" / job["id"]
    directory.mkdir(parents=True)
    path = Path(cfg["inputs"]) / job["model"]
    save(directory / "task.json", dict(job, path=str(path)))
    interpreter = cfg[job["arm"]]["python"]
    cmd = [interpreter, "-I"]
    if job["kind"] == "cli":
        cmd += ["-m", "pgm", "--input", str(path), "--output", "result.json",
                "--budget", str(job["internal"]), "--seed", str(job["seed"]), "--memory-mib", "3072",
                "--mode", job["mode"], "--epsilon", job["epsilon"], "--delta", job["delta"]]
        for variable, state in job["queries"] or ():
            cmd.extend(("--query", f"{variable}:{state}"))
    else:
        cmd += ["-c", PUBLIC]
    ledger = directory / "OWNED.jsonl"
    command = [cfg["candidate"]["python"], "-I", "-c", OWNER, "--ledger", str(ledger),
               "--scope", "certified_fields_preservation", "--job", job["id"], "--mem-gib", "3",
               "--timeout", str(job["outer"]), "--interval", ".02" if job["lane"] == "fm35" else ".01",
               "--cwd", str(directory), "--stdout", "stdout.log", "--stderr", "stderr.log", "--", *cmd]
    save(directory / "launch.json", dict(command=command, time=time.time(), cwd=str(directory),
                                         prior_owned_s=spent, reserved_s=job["outer"]))
    with (directory / "supervisor.log").open("w") as log:
        cpu = child_cpu()
        start = time.monotonic()
        proc = subprocess.run(command, cwd=directory, env=env, stdout=log, stderr=log)
        owned, cpu = time.monotonic() - start, child_cpu() - cpu
    records = [json.loads(line) for line in ledger.read_bytes().splitlines()] if ledger.exists() else []
    terminal = next((r for r in reversed(records) if r["kind"] == "RECEIPT"), {})
    result = directory / "result.json"
    row = dict(id=job["id"], arm=job["arm"], pair=job["pair"], owned_s=owned, cpu_s=cpu,
               supervisor_rc=proc.returncode, terminal=terminal, result_sha256=sha(result) if result.exists() else None,
               finished=time.time())
    with (out / (job["lane"] + ".jsonl")).open("a") as f:
        f.write(json.dumps(row, sort_keys=True) + "\n")
        f.flush()
        os.fsync(f.fileno())
    print(job["id"], round(owned, 3), terminal.get("outcome"), flush=True)
    check(terminal and not terminal["cleanup_unresolved"] and terminal["outcome"] not in
          ("LAUNCH_FAILED", "SUPERVISOR_ERROR_AFTER_LAUNCH"), "failed launch or unclosed owner")
    return owned


def run_lane(out, cfg, lane):
    if cfg["cpus"]:
        os.sched_setaffinity(0, {cfg["cpus"][PANELS.index(lane)]})
    # An existing file means a lane already started. No re-entry or retries.
    (out / (lane + ".jsonl")).touch(exist_ok=False)
    env = environment()
    spent = 0
    for job in read(Path(cfg["inputs"]) / "requests.json"):
        if job["lane"] == lane:
            if lane == "fm35" and spent + job["outer"] > 5400:
                save(out / "UNRUN_BUDGET.json", dict(prior_owned_s=spent, first_unfit=job["id"]))
                break
            spent += execute(out, job, cfg, env, spent)


def run(a):
    cfg = read(a.out / "FREEZE.json")
    attest(a, cfg)
    with (a.out / "STARTED.json").open("x") as f:
        json.dump(dict(freeze=sha(a.out / "FREEZE.json"), time=time.time()), f)
    if cfg["cpus"]:
        lanes = [subprocess.Popen([sys.executable, "-I", str(HERE), "_lane", "--out", str(a.out), "--lane", lane])
                 for lane in PANELS]
        check([p.wait() for p in lanes] == [0] * len(PANELS), "one or more incomplete panels")
    else:
        for lane in PANELS:
            run_lane(a.out, cfg, lane)
    attest(a, cfg)
    save(a.out / "FINISHED.json", dict(unchanged=True, time=time.time()))


def truth(inputs, task):
    if task["reference"] is None:
        return {}
    ref = read(inputs / task["reference"])
    if "answers" in ref:
        check(ref["binding"] == task["binding"], "reference binding")
        return {(r["variable"], r["state"]): (Fraction(r["lo"]), Fraction(r["hi"])) for r in ref["answers"]}
    nums = ref.get("nums", ref.get("numerators"))
    binding = ref.get("binding") or dict(model_sha256=ref["sha256"], evidence_sha256=ref["evidence_sha256"])
    check(binding == task["binding"] and ref["Z"] > 0 and all(sum(row) == ref["Z"] for row in nums),
          "integer reference")
    return {(v, s): (Fraction(n, ref["Z"]),) * 2 for v, row in enumerate(nums) for s, n in enumerate(row)}


def inventory(inputs, task):
    if task["queries"] is not None:
        return [tuple(q) for q in task["queries"]]
    model = inputs / task["model"]
    tokens = model.read_bytes().split()
    n = int(tokens[1])
    obs = list(map(int, Path(str(model) + ".evid").read_bytes().split()))
    check(len(obs) == 1 + 2 * obs[0], "evidence")
    evidence = set(obs[1::2])
    return [(v, s) for v in range(n) if v not in evidence for s in range(int(tokens[2 + v]))]


def labels(d):
    return {f"{r['variable']}:{r['state']}": r["guarantee"] for r in d.get("answers", [])
            if r.get("guarantee") != "NOT_PUBLISHED"}


def verify(inputs, task, d):
    errors = set()
    requested = inventory(inputs, task)
    refs = truth(inputs, task)
    eps = Fraction(task["epsilon"])
    if d["policy"] != "automatic" or any(d[k] != task[k] for k in ("binding", "mode", "memory_mib", "seed")):
        errors.add("binding/policy")
    if any(Fraction(d[k]) != Fraction(task[k]) for k in ("epsilon", "delta")):
        errors.add("contract")
    if (d.get("cli_requested_budget_s", d["requested_budget_s"]) != task["internal"]
            or not d["hard_deadline_respected"] or not d.get("api_hard_deadline_respected", True)
            or d["wall_s"] > task["internal"]):
        errors.add("internal deadline")
    if d["K"] != len(requested) or [(r["variable"], r["state"]) for r in d["answers"]] != requested:
        errors.add("inventory")
    allocations = [Fraction(v) for v in d["risk_allocations"].values()]
    if any(v < 0 for v in allocations) or sum(allocations) > Fraction(task["delta"]):
        errors.add("risk allocation")
    q = d.get("query_problem") or {}
    plan = d.get("execution_plan") or {}
    if d["published"] and (not q.get("fingerprint") or q["fingerprint"] != plan.get("problem")
                           or q["requested_coordinate_count"] != len(requested)
                           or q["query_kind"] != ("explicit" if task["queries"] is not None else "all_nonobserved")):
        errors.add("plan")
    risk = Fraction(0)
    for att in d["attempts"]:
        if "delta" in att:
            risk += Fraction(att["delta"])
        if att.get("accepted") and (att.get("expected_problem") != q.get("fingerprint")
                                    or att.get("worker_problem") != q.get("fingerprint")
                                    or att.get("worker_delta") != att.get("delta")
                                    or not att.get("execution_plan_fingerprint")):
            errors.add("worker")
        commit = att.get("worker_commit")
        if commit and att.get("accepted") and (commit.get("binding") != task["binding"]
                                               or commit.get("delta") != att.get("delta")
                                               or commit.get("request_delta") != task["delta"]
                                               or commit.get("query_problem") != q.get("fingerprint")):
            errors.add("worker commit")
    if risk > Fraction(task["delta"]):
        errors.add("attempt risk")
    max_error = Fraction(0)
    contained = 0
    for r in d["answers"]:
        guarantee = r["guarantee"]
        if guarantee == "NOT_PUBLISHED":
            continue
        coord = r["variable"], r["state"]
        lo, point, hi = map(Fraction, (r["lo"], r["point"], r["hi"]))
        if not 0 <= lo <= point <= hi <= 1 or max(point - lo, hi - point) > eps:
            errors.add("geometry")
        if (guarantee not in RANK or (guarantee == "EXACT" and lo != hi)
                or (task["mode"] == "exact" and guarantee != "EXACT")
                or (guarantee == "PAC" and (task["mode"] != "auto" or risk <= 0))):
            errors.add("guarantee")
        if refs:
            start, stop = refs[coord]
            max_error = max(max_error, abs(start - point), abs(stop - point))
            if max_error > eps or lo > stop or hi < start:
                errors.add("reference")
            contained += lo <= start <= stop <= hi
    count = len(labels(d))
    if count and d["positive_mass_witness"] is not True:
        errors.add("positive mass")
    if d["published"] != count or ((d["outcome"] == "COMPLETE") != (count == len(requested))):
        errors.add("completion")
    return dict(errors=sorted(errors), reference_points=count if refs else 0,
                whole_reference_contained=contained, max_error_upper=str(max_error) if refs and count else None)


def work(att):
    m = att.get("mechanism") or {}
    w = dict(m.get("work") or {})
    keys = ("draws", "cert_evals", "elim_work", "certificate_coordinate_inversions", "polls",
            "streams_created", "work_touches", "configurations", "adds", "multiplies", "source_entries_read")
    for part in (m, m.get("evidence_expansion") or {}, m.get("conditional_bounds") or {}):
        w.update({k: part[k] for k in keys if k in part})
    for i, component in enumerate((m.get("stats") or {}).get("components") or []):
        if isinstance(component, dict):
            stats = component.get("stats") or {}
            w[str(i)] = dict({k: stats[k] for k in keys if k in stats}, **(stats.get("counters") or {}))
    return dict(route=m.get("route", att["backend"]), structural=att.get("structural_route"),
                work=w, outcome=att.get("outcome"), wall_s=att.get("wall_s"),
                methods=[r["method"] for r in m.get("portfolio_attempts", [])])


def score_one(inputs, job, folder, receipt):
    start = time.monotonic()
    terminal = receipt.get("terminal", {})
    d = {}
    try:
        check(receipt and sha(folder / "result.json") == receipt["result_sha256"], "missing or changed result")
        d = read(folder / "result.json")
        validation = verify(inputs, job, d)
        if (not terminal.get("natural_completion") or terminal["wall_s"] > job["outer"]
                or terminal["peak_tree_rss_bytes"] > 3 * (1 << 30) or receipt["supervisor_rc"] != 0):
            validation["errors"].append("owned limit/cleanup")
        measured = [work(att) for att in d.get("attempts", []) if "backend" in att]
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, ArithmeticError) as e:
        validation = dict(errors=[repr(e)])
        measured = []
    result = dict(id=job["id"], name=job["name"], group=job["group"], rep=job["rep"], scope=job["scope"],
                  arm=job["arm"], outcome=d.get("outcome", "MISSING"), validation=validation,
                  valid=not validation["errors"], published=d.get("published", 0), requested=d.get("K"),
                  phases=d.get("phase_timings"), attempts=measured, api_s=d.get("api_wall_s", d.get("wall_s")),
                  owned_s=receipt.get("owned_s"), cpu_s=receipt.get("cpu_s"), invocation_s=terminal.get("wall_s"),
                  peak_tree_rss_bytes=terminal.get("peak_tree_rss_bytes"))
    result["complete"] = result["valid"] and result["outcome"] == "COMPLETE"
    result["external_check_s"] = time.monotonic() - start
    if result["owned_s"] is not None:
        result["with_check_s"] = result["owned_s"] + result["external_check_s"]
    return result, labels(d) if result["valid"] else {}


def compare(index, base, candidate, before, after):
    missing = sorted(set(before) - set(after))
    weaker = sorted(q for q in before.keys() & after.keys() if RANK[after[q]] > RANK[before[q]])
    pair = dict(pair=index, group=base["group"], name=base["name"], rep=base["rep"], scope=base["scope"],
                base=base["id"], candidate=candidate["id"], completion_loss=base["complete"] and not candidate["complete"],
                missing=missing, weaker=weaker, gained=sorted(set(after) - set(before)))
    if base["complete"] and candidate["complete"]:
        for key in ("owned_s", "invocation_s", "api_s"):
            extra = candidate[key] - base[key]
            ratio = candidate[key] / base[key]
            pair[key] = dict(extra_s=extra, ratio=ratio, slow=extra > .1 and ratio > 1.25)
        if any(pair[key]["slow"] for key in ("owned_s", "invocation_s", "api_s")):
            parts = {k: candidate["phases"].get(k, 0) - base["phases"].get(k, 0)
                     for k in set(base["phases"]) | set(candidate["phases"])}
            parts["outside_api_s"] = pair["owned_s"]["extra_s"] - pair["api_s"]["extra_s"]
            def paths(d):
                return [(a["route"], a["structural"], a["methods"]) for a in d["attempts"]]
            pair["review"] = dict(delta_s=parts, largest_measured_phase=max(parts, key=parts.get),
                                  extra_cpu_s=candidate["cpu_s"] - base["cpu_s"],
                                  same_path=paths(base) == paths(candidate),
                                  same_reported_work=([x["work"] for x in base["attempts"]] ==
                                                      [x["work"] for x in candidate["attempts"]]))
    return pair


def score(a):
    cfg = read(a.out / "FREEZE.json")
    inputs = a.inputs or Path(cfg["inputs"])
    check_inputs(inputs)
    jobs = read(inputs / "requests.json")
    check(sha(a.out / "FREEZE.json") == read(a.out / "STARTED.json")["freeze"], "freeze hash")
    check(sha(inputs / "requests.json") == cfg["requests_sha256"], "requests changed")
    receipts = {}
    complete_order = True
    for lane in PANELS:
        path = a.out / (lane + ".jsonl")
        rows = [json.loads(line) for line in path.read_bytes().splitlines()] if path.exists() else []
        complete_order &= [row["id"] for row in rows] == [job["id"] for job in jobs if job["lane"] == lane]
        receipts.update({row["id"]: row for row in rows})
    pairs, results = [], []
    for i in range(0, len(jobs), 2):
        arms = {}
        for job in jobs[i:i + 2]:
            result, published = score_one(inputs, job, a.out / "runs" / job["id"], receipts.get(job["id"], {}))
            arms[job["arm"]] = result, published
            results.append(result)
        pairs.append(compare(i // 2, arms["base"][0], arms["candidate"][0], arms["base"][1], arms["candidate"][1]))
    groups = {}
    for group in sorted({r["group"] for r in results}):
        groups[group] = {}
        for arm in ("base", "candidate"):
            rows = [r for r in results if r["group"] == group and r["arm"] == arm]
            groups[group][arm] = dict(requests=len(rows), completed=sum(r["complete"] for r in rows),
                                      published=sum(r["published"] for r in rows if r["valid"]),
                                      outcomes=dict(Counter(r["outcome"] for r in rows)),
                                      owned_s=sum(r["owned_s"] or 0 for r in rows),
                                      external_s=sum(r["external_check_s"] for r in rows))
    losses = [r for r in pairs if r["completion_loss"] or r["missing"] or r["weaker"]]
    invalid = [r["id"] for r in results if not r["valid"]]
    incomplete = [r["id"] for r in results if r["group"] not in ("short", "partial") and not r["complete"]]
    closed = complete_order and (a.out / "FINISHED.json").exists()
    summary = dict(groups=groups, completed_schedule=closed, loss_pairs=[r["pair"] for r in losses],
                   completion_losses=sum(r["completion_loss"] for r in pairs),
                   coordinate_losses=sum(len(r["missing"]) for r in pairs),
                   guarantee_losses=sum(len(r["weaker"]) for r in pairs),
                   slow_pairs=[r["pair"] for r in pairs if "review" in r],
                   invalid=invalid, required_incomplete=incomplete,
                   preservation_pass=closed and not losses and not invalid and not incomplete)
    for name, data in (("RESULTS", results), ("PAIRS", pairs), ("SUMMARY", summary)):
        save(a.out / (name + ".json"), data)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "freeze", "run", "score", "_lane"))
    for flag in ("archives", "base", "candidate", "out", "inputs"):
        parser.add_argument("--" + flag, type=Path)
    parser.add_argument("--cpus", help="three comma-separated CPU IDs on Linux, otherwise serial")
    parser.add_argument("--lane", choices=PANELS)
    args = parser.parse_args()
    for flag in ("inputs", "out"):
        if getattr(args, flag) is not None:
            setattr(args, flag, getattr(args, flag).resolve())
    if args.action == "_lane":
        run_lane(args.out, read(args.out / "FREEZE.json"), args.lane)
    else:
        globals()[args.action](args)
