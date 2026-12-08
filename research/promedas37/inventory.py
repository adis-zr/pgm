"""Exact input-side arithmetic and a separate reconciliation of historical counts.

Run from repository root under the FM37 owner. No pgm imports, original model
construction, inference, floating-point proof constants or fitting.
"""
from collections import Counter
from fractions import Fraction as F
from hashlib import sha256
import json
from math import comb, factorial, prod, ceil
from pathlib import Path

DOC = Path("documentation/promedas36")
FIX = Path("documentation/promedas36r/analysis")
CAP = 2 << 30
H = F(1, 16)
TARGET = F(1, 100)
# The displayed decimals below are upward-rounded exact inequalities.
GOALS = {"A": F("0.00015"), "B": F("0.0072"), "C": F("0.00016")}
SIZES = (32, 64, 96, 128)
SEED = 1701
DOMAIN = "PGM-FM36-fresh-v1"


def load(path):
    return json.loads(path.read_text())


def upward(x):
    return f"{ceil(10**12*x)//10**12}.{ceil(10**12*x)%10**12:012d}"


def parameters(profile):
    return (2 if profile == "C" else 1, F(1, 4 if profile in "BD" else 64))


def tail(d, mu, k):
    return sum(comb(d, a) * H**a * (1-H)**(d-a)
               * mu**(k+1-a) / factorial(k+1-a) for a in range(d+1))


def inflation(p):
    return F(2**120, 2**(p-1)) + F(1, 2**39)


def shape(r, profile):
    assert 32 <= r <= 128 and (profile != "C" or r % 2 == 0)
    e = r*r // (2 if profile == "C" else 1)
    # R unary roots, E-R ternary gates, R binary terminal factors.
    n = r + (e-r) + r
    s = 3*r + 11*(e-r) + 6*r
    p = 256 + 2 * (s + 2*n + 1).bit_length()
    return e, n, s, p


def prices(r, profile, L, G, chains, roots, q):
    e, n, S, p = shape(r, profile)
    s = S + q + 1
    k2 = sum(comb(r, j) for j in range(3))
    k3 = k2 + comb(r, 3)
    h3 = sum(comb(r-1, j) for j in range(3))
    B = 4096 + 256 * s * (s+1)
    # Group fixed/global, incidence and query terms separately.
    shared = 64 + 40*r + 4*e + 4*G + 7*q
    p2 = shared + 6*r + 16*k2 + 28*comb(r+1, 2) + 46*r*e + 6*(r+1)*L
    p3 = shared + 12*r + 20*k3 + 26*h3*e + 6*(1+h3)*L
    # Evaluate even the mathematically huge counts here. Production short-circuits.
    pf = (64 + 40*S - (2*r+2) + (1 << r)*(8*r+6+6*roots+chains+5*L+3*G)
          + 4*G + 2*chains + 2*roots + 6*q)
    w2 = (1 << 20) + 2048*(k2+s)
    w3 = (1 << 20) + (4096 + 32*((p+7)//8))*(k3+s)
    wf = (1 << 20) + 2048*s + 1024*r*(r+3)
    return dict(R=r, M=r, E=e, n=n, S=S, s=s, L_Q=L, G=G, H=chains, T=roots,
                q=q, K2=k2, K3=k3, H3=h3, B=B, precision_bits=p,
                P2=p2, P3=p3, PF=pf, W2=w2, W3=w3, WF=wf)


def uniform(profile):
    d, mu = parameters(profile)
    cases = range(32, 129, 2 if profile == "C" else 1)
    maxima = {2: F(0), 3: F(0)}
    zmin, slack, precisions = F(1), [], []
    veto_all, veto_both = [], []
    for r in cases:
        e, n, S, p = shape(r, profile)
        precisions.append(p)
        low = prices(r, profile, 0, 0, 0, 0, 8)
        high = prices(r, profile, e, e-r, r, r, 2*e)
        assert low["PF"] > high["B"]
        excess = low["B"] - high["P2"] - high["P3"]
        assert excess >= 0 and high["W2"] <= CAP
        slack.append(excess)
        if high["W3"] > CAP:
            veto_all.append(r)
        if low["W3"] > CAP:
            veto_both.append(r)
        if r == 128:
            assert low["W3"] > CAP
        if r <= 96:
            assert high["W3"] <= CAP
        assert 282 <= p <= 292
        # Lower and upper bounds on the support witness itself across all leaks.
        support = F(121, 128)**r if profile == "D" else F(121, 128)
        z = H**d * (1-mu) * support
        zmin = min(zmin, z)
        assert z > F(1, 2**16)
        zbest = H**d * (1-mu) * (F(31, 32)**r if profile == "D" else 1)
        for k in (2, 3):
            u = tail(d, mu, k)
            worst = u/(z+u) + inflation(p)
            maxima[k] = max(maxima[k], worst)
            if profile == "A" or (profile in "BC" and k == 3):
                assert worst < GOALS[profile] < TARGET
            else:
                # The prior-only sufficient test fails even at the best such
                # witness. It cannot rule out a tighter certificate.
                assert u/(zbest+u) > TARGET
    for veto in (veto_all, veto_both):
        assert veto == [r for r in cases if r >= veto[0]]
    return dict(size_count=len(cases), precision_range=[min(precisions), max(precisions)],
                Z_floor=str(zmin), U=[str(tail(d, mu, k)) for k in (2, 3)],
                width_ceiling_up=[upward(maxima[k]) for k in (2, 3)],
                min_B8_minus_full_P2_P3=min(slack), first_W3_veto_ALL=veto_all[0],
                first_W3_veto_both=veto_both[0])


def digest(r, *key):
    return sha256(json.dumps([DOMAIN, SEED, r, *key], separators=(",", ":")).encode("ascii")).digest()


def order(r, values, label, *extra):
    return sorted(values, key=lambda i: (digest(r, label, *extra, i), i))


def specification(r, profile, binding):
    """Reconstruct only source properties and positions from the protocol keys."""
    d, mu = parameters(profile)
    e, n, S, p = shape(r, profile)
    ordinary = range(d, r)
    weights = [1 + int.from_bytes(digest(r, "weight", i), "big") % 4 for i in ordinary]
    priors = [H]*d + [mu*w/sum(weights) for w in weights]
    assert sum(priors[d:]) == mu and all(F(1, 2**16) <= x <= F(1, 4) for x in priors)
    assert sum(x/(1-x) for x in priors) < 1
    # With split drivers, test membership by inverse permutation and cyclic distance.
    ranks = {j: a for a, j in enumerate(order(r, range(r), "support-findings"))}
    offsets = order(r, range(r), "support-offsets")
    leaks = [ (F(1, 2), F(3, 4), F(7, 8))[int.from_bytes(digest(r, "leak", j), "big") % 3]
              for j in range(r) ]
    driver = F(1, 16 if profile == "D" else 16*r)
    scalars = {F(0), F(1), *priors, *leaks, driver}
    lengths, terminals, degrees = [], [], Counter()
    for j in range(r):
        connected = [0] if d == 1 else [int(j >= r//2)]
        connected += [i for i in ordinary if d == 1 or (ranks[j]-offsets[i-d]) % r < r//2]
        chain = order(r, connected, "chain", j)
        assert len(chain) == len(set(chain)) and 2 <= len(chain) <= r
        assert sum(i < d for i in chain) == 1
        degrees.update(chain)
        lengths.append(len(chain))
        terminals.append(r + sum(lengths) - 1)
        th = [driver if i < d else F(1 + int.from_bytes(digest(r, "inhibition", j, i), "big") % 3, 4)
              for i in chain]
        scalars.update(th)
        scalars.add(th[0]*th[1])  # first gate, later tp*theta = 0
    scalars.update({1-x for x in scalars})
    bits = max(max(x.numerator.bit_length(), x.denominator.bit_length()) for x in scalars)
    assert bits <= 16 and bits <= 512 + (S+n+1).bit_length()
    assert set(degrees) == set(range(r)) and set(degrees.values()) == {r//d}
    assert sum(lengths) == e and terminals[-1] == n-1
    evidence = str(r) + "".join(f" {v} 1" for v in terminals) + "\n"
    assert sha256(evidence.encode()).hexdigest() == binding["evidence_sha256"]
    # A gate at prefix length t is t-2 positions from the chain's first gate.
    js = order(r, range(r), "query-findings")[:2]
    focus = [0, order(r, ordinary, "query-root")[0]]
    lengths_q = []
    for j, multiplier in zip(js, (1, 3)):
        t = max(2, min(lengths[j], (multiplier*lengths[j]+2)//4))
        lengths_q.append(t)
        focus.append(terminals[j] - lengths[j] + t - 1)
    all_vars = sorted(set(range(n)) - set(terminals))
    assert len(set(focus)) == 4 and set(focus) <= set(all_vars)
    fail = [leak*driver for leak in leaks]
    union = max(F(0), 1-sum(fail))
    product = prod(1-b for b in fail)
    assert product >= union
    return dict(FOCUSED=(focus, sum(lengths_q), 2, 2, 2), ALL=(all_vars, e, e-r, r, r),
                product=product, union=union, bits=bits, lengths=lengths,
                focused_findings=js, root_degrees=list(degrees.values()))


def endpoints(x, spec, scope, k):
    """COST.md, conditional on reaching the last operation of this action."""
    r, e = x["R"], x["E"]
    K = x[f"K{k}"]
    Hk = r if k == 2 else x["H3"]
    degrees = spec["lengths"]
    W = [K - sum(comb(r-d, a) for a in range(k+1)) for d in degrees]
    base = 32*r + 6*r + 4*e + 2*r*Hk + 4*K + 2*e*Hk + 6*sum(W) + 8
    if k == 2:
        # Count the singleton and pair unions by transposing the incidences.
        unions = sum(d + comb(r, 2) - comb(r-d, 2) for d in spec["root_degrees"])
        base += 2 + 20*r + 26*comb(r, 2) + 2*r*e + 20*unions
    requested = range(r) if scope == "ALL" else spec["focused_findings"]
    recover = 2*x["T"]*Hk + sum(6 + 2*degrees[j]*Hk + 8*W[j] for j in requested)
    recover += 6*(1+Hk)*x["L_Q"] + 4*x["G"] + 7*x["q"]
    assert base + recover <= x[f"P{k}"]
    return base + recover


def check_task(t, pred, spec):
    r, profile, scope = t["R"], t["profile"], t["scope"]
    assert [t["epsilon"], t["delta"], t["mode"], t["seed"]] == ["1/200", "0", "deterministic", SEED]
    vs, L, G, chains, roots = spec[scope]
    coords = [[v, state] for v in vs for state in (0, 1)]
    assert sha256((json.dumps(coords, indent=2) + "\n").encode()).hexdigest() == t["query_sha256"]
    assert len(coords) == t["coordinate_count"]
    x = prices(r, profile, L, G, chains, roots, len(coords))
    for key in ("R", "M", "E", "n", "S", "s", "L_Q", "G", "H", "T", "q", "K2", "K3", "H3", "B", "precision_bits"):
        assert pred[key] == x[key], (t["id"], key)
    assert (pred["profile"], pred["scope"]) == (profile, scope)
    for arm, suffix in (("rare", "2"), ("three", "3"), ("findings", "F")):
        price, memory = x["P"+suffix], x["W"+suffix]
        reason = "WORK" if price > x["B"] else "MEMORY" if memory > CAP else "ADMITTED_AT_MAX_WORKSPACE"
        if suffix == "F" and r >= x["B"].bit_length():
            price = None
        assert pred["quotes"][arm] == dict(endpoints=price, workspace_bytes=memory, reason=reason)
    d, mu = parameters(profile)
    assert F(pred["product_support_lower"]) == spec["product"]
    assert F(pred["union_support_lower"]) == spec["union"]
    z = H**d * (1-mu) * spec["product"]
    assert z == F(pred["retained_mass_lower"]) and z > F(1, 2**16)
    for k in (2, 3):
        u = tail(d, mu, k)
        x[f"if_finished{k}"] = endpoints(x, spec, scope, k)
        width = u/(z+u)
        original = pred["tails"][str(k)]
        assert F(original["upper"]) == u and F(original["width_upper"]) == width
        inflated = width + inflation(x["precision_bits"])
        assert original["sufficient"] == (width < TARGET) == (inflated < TARGET)
        x[f"width{k}_up"] = upward(inflated)
    x["price_at_cap"] = x["P2"] + (x["P3"] if x["W3"] <= CAP else 0)
    assert x["price_at_cap"] <= x["B"]
    return x


def main():
    if not __debug__:
        raise RuntimeError("assertions must be enabled")
    uniform_bounds = {p: uniform(p) for p in "ABCD"}
    inventory = load(DOC / "INVENTORY.json")
    assert (inventory["domain"], inventory["seed"]) == (DOMAIN, SEED)
    models = {m["name"]: m for m in inventory["models"]}
    assert len(inventory["models"]) == 16 and set(models) == {f"{p}{r:03d}" for r in SIZES for p in "ABCD"}
    expected = {name+"-"+scope for name in models for scope in ("ALL", "FOCUSED")}
    predictions = load(DOC / "PREDICTIONS.json")
    historical = load(FIX / "COMBINED.json")
    tasks = inventory["tasks"]
    for rows, key in ((predictions, "id"), (tasks, "id"), (historical, "task")):
        assert len(rows) == 32 and {row[key] for row in rows} == expected
    preds = {v["id"]: v for v in predictions}
    specs = {}
    for name, m in models.items():
        r, profile = m["R"], m["profile"]
        assert name == f"{profile}{r:03d}"
        assert shape(r, profile)[:3] == (m["E"], m["n"], m["S"])
        assert len(bytes.fromhex(m["binding"]["model_sha256"])) == 32
        specs[name] = specification(r, profile, m["binding"])
    results = {}
    for t in tasks:
        name = t["name"]
        assert t["id"] == name+"-"+t["scope"]
        assert all(t[k] == v for k, v in models[name].items())
        results[t["id"]] = check_task(t, preds[t["id"]], specs[name])
    # Only now consult the historical publication and query-savings outcomes.
    pairs = {}
    original = load(DOC / "QUERY_SAVINGS.json")
    assert len(original) == 16 and {v["model"] for v in original} == set(models)
    for entry in original:
        name = entry["model"]
        a, f = results[name+"-ALL"], results[name+"-FOCUSED"]
        for key, row in (("all", a), ("focused", f)):
            assert (entry[key+"_L"], entry[key+"_q"]) == (row["L_Q"], row["q"])
        delta = []
        for label, degree in (("P2", a["R"]), ("P3", a["H3"])):
            diff = 6*(1+degree)*(a["L_Q"]-f["L_Q"]) + 4*(a["G"]-f["G"]) + 7*(a["q"]-f["q"])
            assert diff == a[label]-f[label] > 0
            delta.append(diff)
        pairs[name] = delta
    repair = load(FIX / "QUERY_SAVINGS.json")
    assert len(repair) == 2 and {v["model"] for v in repair} == {"A096", "A128"}
    for entry in repair:
        name = entry["model"]
        assert entry["both_validated"] and entry["same_methods"]
        assert 0 < entry["focused_endpoints"] < entry["all_endpoints"]
        for key in ("all", "focused"):
            assert entry[key+"_endpoints"] == results[name+"-"+key.upper()]["if_finished2"]
    # Comparison constants transcribed from FM36 REPORT, completed request table.
    for task, both, rare in (("B064-ALL", 130487002, 7867470),
                             ("C064-ALL", 81423728, 5088292),
                             ("B096-FOCUSED", 192839574, 15526074),
                             ("C096-FOCUSED", 132843296, 10736878)):
        x = results[task]
        assert (x["if_finished2"], x["if_finished3"]) == (rare, both-rare)
    counts = {p: [0, 0] for p in "ABCD"}
    published = validated = 0
    for row in historical:
        key, p = row["task"], row["profile"]
        assert key == f"{p}{row['R']:03d}-{row['scope']}"
        assert row["published"] == (results[key]["q"] if row["complete"] else 0)
        assert row["validated_complete"] == (row["accuracy_status"] == "VALIDATED")
        assert (row["complete"] and not row["validated_complete"]) == key.startswith("B032-")
        assert (row["accuracy_status"] == "REFERENCE_UNRESOLVED") == key.startswith("B032-")
        if key == "C096-FOCUSED":
            assert row["validated_complete"]
        counts[p][0] += row["complete"]
        counts[p][1] += row["validated_complete"]
        published += row["published"]
        validated += row["published"] * row["validated_complete"]
    assert counts == {"A":[8,8], "B":[5,3], "C":[5,5], "D":[0,0]}
    assert (published, validated) == (76880, 74824)
    fields = "L_Q q precision_bits B P2 P3 W2 W3 price_at_cap width2_up width3_up if_finished2 if_finished3".split()
    print(json.dumps(dict(profile_bounds=uniform_bounds,
          source_bits_max=max(x["bits"] for x in specs.values()), checked_quotes=96,
          model_identity="accepted FM36 digests, model bytes not regenerated",
          checked_evidence_digests=16, checked_query_digests=32,
          price_fields=fields, price_rows={k:[v[a] for a in fields] for k,v in results.items()},
          deltas_P2_P3=pairs, historical_complete_validated=counts,
          historical_published_validated=[published,validated], B32_reference="OPEN"),
          sort_keys=True))


if __name__ == "__main__":
    main()
