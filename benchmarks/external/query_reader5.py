"""Independent round-5 reader: exact requested inventory and per-cell contract.

The historical all-marginal reader is unchanged. This copy retains its exact
rational geometry, witness, binding, guarantee, policy and cleanup checks.
"""
from fractions import Fraction as F
import json
from pathlib import Path
try:
    from .run_suite import metadata, ROW_LABELS
except ImportError:
    from run_suite import metadata, ROW_LABELS

def check_pgm(path, task, contract=None, budget_s=20):
    """independent check of a result record: original inventory, exact rational geometry, labels, witness, simplex, binding --
    plus the ARM CONTRACT (policy / version / configuration / allowed backends / risk shares / epsilon / delta / deadline / terminal attempts)"""
    d = json.loads(Path(path).read_text())
    cards, ev = metadata(task)
    full = {(v, a) for v, k in enumerate(cards) if v not in ev for a in range(k)}
    expected = full if task.get("queries") is None else {tuple(pair) for pair in task["queries"]}
    if not expected <= full or (task.get("queries") is not None and len(expected) != len(task["queries"])):
        raise ValueError("Frozen query inventory is invalid")
    epsilon = F(contract["epsilon"]) if contract else F(task.get("epsilon", "1/200"))
    seen = set(); pubs = {}; labels = {}; faults = []; maxradius = F(0); maxwidth = F(0)
    for row in d.get("answers", []):
        key = (row.get("variable", row.get("var")), row.get("state"))
        if any(type(x) is not int for x in key): faults.append("noninteger coordinate identifier")
        if key in seen: faults.append("duplicate coordinate")
        seen.add(key)
        if key not in expected: faults.append("unexpected coordinate")
        if row.get("guarantee") in ("NOT_PUBLISHED", "NONE"): continue
        if row.get("guarantee") is None and all(row.get(k) is None for k in ("point", "lo", "hi")): continue
        if row.get("guarantee") not in ROW_LABELS: faults.append("unknown row guarantee")
        try:
            lo, hi, point = (F(str(row[k])) for k in ("lo", "hi", "point")); radius = max(point - lo, hi - point)
            if not 0 <= lo <= point <= hi <= 1 or radius > epsilon: faults.append("invalid probability geometry")
            if row.get("guarantee") == "EXACT" and not lo == point == hi: faults.append("nonpoint exact row")
            pubs[key] = (lo, hi, point); labels[key] = row.get("guarantee"); maxradius = max(maxradius, radius); maxwidth = max(maxwidth, hi - lo)
        except Exception as e:
            faults.append("invalid rational: " + repr(e))
    if seen != expected: faults.append("query inventory mismatch")
    if d.get("K") != len(expected) or d.get("published") != len(pubs): faults.append("reported counts mismatch")
    if pubs and d.get("positive_mass_witness") is not True: faults.append("missing positive mass witness")
    if len(pubs) == len(expected) and d.get("guarantee") not in ("EXACT", "DETERMINISTIC", "PAC"): faults.append("unknown aggregate guarantee")
    if pubs and d.get("guarantee") == "EXACT" and any(l != "EXACT" for l in labels.values()): faults.append("aggregate EXACT over non-exact rows")
    if pubs and d.get("guarantee") == "DETERMINISTIC" and any(l.startswith("PAC") for l in labels.values()): faults.append("aggregate DETERMINISTIC over PAC rows")
    binding = d.get("binding") or {}
    if binding.get("model_sha256") != task["model_sha256"] or binding.get("evidence_sha256") != task["evidence_sha256"]: faults.append("input binding mismatch")
    for v, k in enumerate(cards):
        if v in ev or not all((v, a) in pubs for a in range(k)): continue
        if not sum(pubs[v, a][0] for a in range(k)) <= 1 <= sum(pubs[v, a][1] for a in range(k)): faults.append("simplex enclosure mismatch")
    contract_faults = []
    if contract and d.get("mode", "auto") != contract.get("mode", "auto"):
        contract_faults.append("requested mode mismatch")
    if any(str(label).startswith("PAC") for label in labels.values()) and F(contract["delta"] if contract else d.get("delta", "0")) <= 0:
        contract_faults.append("PAC publication with zero requested risk")
    if contract:
        if contract["reader"] == "legacy":
            argv = d.get("argv") or []
            for i in range(0, len(contract["argv_required"]), 2):
                flag, val = contract["argv_required"][i], contract["argv_required"][i + 1]
                if flag not in argv or argv[argv.index(flag) + 1] != val: contract_faults.append("argv %s" % flag)
            for k, v in contract["recorded"].items():
                if str(d.get(k)) != v: contract_faults.append("recorded %s=%r" % (k, d.get(k)))
            # STEP2_AMENDMENT_2: the legacy engine's own contract is the outer 20 s receipt plus its 19.5 s budget; at DEADLINE it keeps the partial
            # rows computed before the deadline and its internal wall includes the deadline handling / serialization.  A partial publication
            # with an internal wall past 19.5 s is recorded as a DIAGNOSTIC (never a completion), not as a contract fault; the new public
            # arms are held to `hard_deadline_respected` instead.
            late_partial = bool(d.get("wall_s") is not None and d["wall_s"] > (budget_s - 0.5))
            if d.get("wall_s") is None: contract_faults.append("internal wall missing")
            elif late_partial and d.get("outcome") in ("COMPLETE", "EXACT"): contract_faults.append("internal wall exceeds the allowance (completing status)")   # STEP2_AMENDMENT_2 rev 2: only non-completing statuses are diagnostics
        else:
            if d.get("policy") != contract["policy"]: contract_faults.append("policy %r" % d.get("policy"))
            if "policy_version" in contract and d.get("policy_version") != contract["policy_version"]: contract_faults.append("policy_version %r" % d.get("policy_version"))
            if str(d.get("epsilon")) != contract["epsilon"] or str(d.get("delta")) != contract["delta"]: contract_faults.append("epsilon/delta %r/%r" % (d.get("epsilon"), d.get("delta")))
            if d.get("hard_deadline_respected") is not True: contract_faults.append("hard deadline not respected")
            used = [a.get("backend") for a in d.get("attempts") or []]
            if any(b not in contract["backends_allowed"] for b in used): contract_faults.append("backend outside the policy: %r" % used)
            if "risk_shares" in contract:
                expected_alloc = {k: str(F(v) * F(contract["delta"])) for k, v in contract["risk_shares"].items()}      # the result records ABSOLUTE prospective allocations = share x requested delta
                if (d.get("risk_allocations") or {}) != expected_alloc: contract_faults.append("risk allocations %r (expected %r)" % (d.get("risk_allocations"), expected_alloc))
            if "configuration" in contract:
                for a in d.get("attempts") or []:
                    cfg = a.get("configuration") or {}
                    for k, v in contract["configuration"].items():
                        if cfg.get(k) != v: contract_faults.append("attempt configuration %s=%r" % (k, cfg.get(k)))
            for a in d.get("attempts") or []:
                if a.get("outcome") in ("NOT_STARTED", "CLEANUP_UNRESOLVED") or (a.get("cleanup_final") or {}).get("unresolved") or (a.get("cleanup") or {}).get("unresolved") or (a.get("cleanup_interrupt") or {}).get("unresolved"):
                    contract_faults.append("unresolved attempt (terminal cleanup contract): %s" % a.get("outcome"))
                if a.get("accepted") is False and a.get("staged_candidate_rejected") and d.get("outcome") in ("COMPLETE", "EXACT") and len(d.get("attempts") or []) == 1:
                    contract_faults.append("published success from a rejected staged candidate")
            total = sum((F(x) for x in (d.get("risk_allocations") or {}).values()), F(0))
            if (d.get("risk_allocations") is not None) and total > F(contract["delta"]): contract_faults.append("prospective risk exceeds delta")
            if pubs and any(l.startswith("PAC") for l in labels.values()) and d.get("mode", "auto") != "auto": contract_faults.append("PAC rows under a non-PAC mode")
    return dict(output_valid=not faults, validation_faults=sorted(set(faults)), contract_valid=not contract_faults, contract_faults=sorted(set(contract_faults)), legacy_internal_wall_past_allowance=(late_partial if contract and contract["reader"] == "legacy" else None),
                solver_outcome=d.get("outcome"), guarantee=d.get("guarantee"), published=len(pubs), K=len(expected),
                all_queries_returned=not faults and len(pubs) == len(expected) and d.get("outcome") in ("COMPLETE", "EXACT"),
                max_published_radius=float(maxradius), max_published_width=float(maxwidth), backend=d.get("backend"),
                policy=d.get("policy"), policy_version=d.get("policy_version"), risk_allocations=d.get("risk_allocations"),
                attempts=[dict(backend=a.get("backend"), outcome=a.get("outcome"), wall_s=a.get("wall_s")) for a in (d.get("attempts") or [])] or None,
                route=((d.get("mechanism") or {}).get("route") if isinstance(d.get("mechanism"), dict) else None), solver_wall_s=d.get("wall_s"),
                published_rows={"%d:%d" % k: dict(lo=str(v[0]), hi=str(v[1]), point=str(v[2]), label=labels[k]) for k, v in pubs.items()})



def check_public_output(frozen, path, task, contract, receipt):
    """Retain the original validator, with one prospectively declared refusal rule.

    A missed inner publication deadline can validly suppress every answer and
    return a typed refusal before the outer supervisor deadline. This is never
    a successful inference or a finite latency denominator. No other original
    contract fault is removed, and earlier campaign freezes remain strict.
    """
    import json
    import math
    from pathlib import Path
    import sys
    original = sys.modules[__name__]

    checked = original.check_pgm(path, task, contract, frozen.get("budget_s", 20))
    rules = (frozen.get("protocol") or {}).get("output_validation") or {}
    raw = json.loads(Path(path).read_text())
    if rules.get("claimed_publication_timestamps") == "finite_within_cli_and_recorded_api_budgets":
        claimed = checked.get("published", 0) > 0 or raw.get("outcome") in ("COMPLETE", "EXACT")
        if claimed:
            def number(value):
                return type(value) in (int, float) and math.isfinite(value) and value >= 0
            faults = list(checked.get("contract_faults", []))
            cli_wall = raw.get("wall_s")
            cli_allowance = frozen.get("pgm_allowance_s", 19.5)
            if not number(cli_wall) or not number(cli_allowance) or cli_wall > cli_allowance:
                faults.append("published/completing result has invalid or late CLI wall")
            requested = raw.get("requested_budget_s")
            if "requested_budget_s" in raw and (not number(requested) or requested <= 0 or requested > cli_allowance):
                faults.append("published/completing result has invalid requested API budget")
            if "api_wall_s" in raw:
                api_wall = raw["api_wall_s"]
                if (not number(api_wall) or not number(requested) or requested <= 0
                        or api_wall > requested or not number(cli_wall) or api_wall > cli_wall):
                    faults.append("published/completing result has invalid or late API wall")
            if "api_hard_deadline_respected" in raw and raw["api_hard_deadline_respected"] is not True:
                faults.append("published/completing result has a refused API publication deadline")
            checked["contract_faults"] = sorted(set(faults))
            checked["contract_valid"] = not faults
    rule = rules.get("late_empty_deadline_refusal")
    if rule != "typed_nonanswer_with_clean_outer_completion":
        return checked
    answers = raw.get("answers")
    wall = raw.get("wall_s")
    outer_wall = receipt.get("wall_s")
    coherent = bool(
        checked.get("output_valid") is True
        and raw.get("outcome") == "DEADLINE" and raw.get("guarantee") == "NONE"
        and type(raw.get("published")) is int and raw["published"] == 0 and checked.get("published") == 0
        and raw.get("hard_deadline_respected") is False and raw.get("max_published_radius") is None
        and isinstance(answers, list) and all(
            row.get("guarantee") == "NOT_PUBLISHED" and all(row.get(field) is None for field in ("lo", "hi", "point"))
            for row in answers)
        and isinstance(wall, (int, float)) and not isinstance(wall, bool) and math.isfinite(wall) and wall >= 0
        and isinstance(outer_wall, (int, float)) and math.isfinite(outer_wall)
        and 0 <= wall <= outer_wall <= frozen.get("budget_s", 20)
        and receipt.get("outcome") == "COMPLETED" and receipt.get("returncode") == 0
        and receipt.get("cleanup_unresolved") is False and receipt.get("group_empty_at_receipt") is True
        and receipt.get("nested_groups_live_at_receipt") == 0
    )
    if coherent and "hard deadline not respected" in checked.get("contract_faults", []):
        checked["contract_faults"] = [fault for fault in checked["contract_faults"] if fault != "hard deadline not respected"]
        checked["contract_valid"] = not checked["contract_faults"]
        checked["all_queries_returned"] = False
        checked["late_empty_deadline_refusal"] = True
        checked["late_refusal_wall_s"] = wall
        checked["late_refusal_api_wall_s"] = raw.get("api_wall_s")
    return checked
