"""Frozen DENSE-QUERY-1 inventory. No inference imports or entropy draw.

Only the offline coordinator and replay use this file. The primary coordinator
supplies the single sealed salt. The worker receives the model, empty evidence
and one original query under neutral filenames. See DESIGN.md.
"""
import hashlib
import importlib.util
from itertools import combinations, product
import json
import math
from pathlib import Path
import random
import re
from fractions import Fraction as F

LABELS = range(4)
U, W = (1, 1, -1, -1), (1, -1, 1, -1)
C = F(3, 16)
PREFIX = "PGM-DENSE-QUERY-1/"
ARMS = ("GFA", "FAG", "AGF", "GAF", "AFG", "FGA")
EVIDENCE = b"0 \n"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def pack(value):
    return (json.dumps(value, default=str, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def schedule():
    rows = []
    for i, (n, key, tilt) in enumerate(product((64, 128), (0, 1), (-1, 1))):
        for j, target in enumerate("YX" if i % 2 else "XY"):
            for arm in ARMS[(2*i+j) % 6]:
                rows.append(dict(slot=f"{len(rows):02d}", i=i, n=n, key=key, tilt=tilt,
                                 target=target, arm=arm))
    require(len(rows) == len({(s["i"], s["target"], s["arm"]) for s in rows}) == 48,
            "unbalanced schedule")
    return rows


def controls():
    out = []
    for i, (targets, arms, kind) in enumerate((
            ("XY", "FF", "normal"), ("XY", "AA", "normal"),
            ("XY", "FF", "normal"), ("XY", "AG", "normal"),
            ("XY", "FF", "normal"), ("X", "A", "unsupported"),
            ("X", "A", "budget"))):
        model = 2 if kind == "budget" else i
        for target, arm in zip(targets, arms, strict=True):
            out.append(dict(slot=f"c{len(out):02d}", i=model, n=6, key=model//2,
                            tilt=(-1, 1, -1, 1, 1, 1)[model], target=target, arm=arm, kind=kind))
    return out


def paths(row):
    i = row["i"]
    return f"{i}.uai", f"{i}-{row['target']}.json"


def query(site):
    return ('{"kind":"marginal","sites":[%d],"epsilon":"1/200","delta":"1/1000000"}\n' % site).encode()


def _engine():
    source = Path(__file__).resolve().parents[1] / "dense_scaling_1" / "models.py"
    spec = importlib.util.spec_from_file_location("ds1_unmodified_generator", source)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.ladder


def _parse(raw):
    """Strict parser for this inventory including the order of the two axes."""
    it = iter(raw.decode("ascii").split())
    require(next(it) == "MARKOV", "wrong model kind")
    n = int(next(it))
    require([int(next(it)) for _ in range(n)] == [4]*n, "cardinalities")
    scopes = [tuple(int(next(it)) for _ in range(int(next(it)))) for _ in range(int(next(it)))]
    out = {}
    for scope in scopes:
        require(1 <= len(scope) <= 2 and len(set(scope)) == len(scope)
                and all(0 <= i < n for i in scope) and scope not in out, "scope")
        require(int(next(it)) == 4**len(scope), "length")
        out[scope] = tuple(F(next(it)) for _ in range(4**len(scope)))
        require(min(out[scope]) > 0, "positivity")
    require(next(it, None) is None, "trailing data")
    return n, out


def _encode(n, factors):
    lines = ["MARKOV", str(n), " ".join(["4"]*n), str(len(factors))]
    lines.extend(f"{len(s)} " + " ".join(map(str, s)) for s in factors)
    for table in factors.values():
        lines.extend((str(len(table)), " ".join(map(str, table))))
    return ("\n".join(lines) + "\n").encode()


def _clique(ladder, stream, n, strength):
    raw = ladder(stream, strength, n)
    k, factors = _parse(raw)
    require(k == n and list(factors) == [(i,) for i in range(n)] + list(combinations(range(n), 2))
            and _encode(k, factors) == raw, "ladder serialization")
    return factors, digest(raw)


def _uniform():
    return {s: (F(1),)*4**len(s) for s in [(0,), (1,), (2,), (0, 1), (0, 2), (1, 2)]}


def _sign(pair):
    return tuple(1 + C*a*b for a, b in product(pair, U))


def _plant(left, right, l, tilt, kind):
    """Operate only after the complete original tables have been drawn."""
    factors = left.copy()
    factors[0, 1] = _sign(W)
    factors[0, 2] = _sign(U)
    for s, table in right.items():
        factors[tuple(i+l for i in s)] = table
    factors[l,] = tuple(x*(1+tilt*F(3, 4)*u) for x, u in zip(right[0,], U, strict=True))
    bridge = _sign(U)
    if kind == "ratio":  # tiny validation only
        bridge = tuple(x*(8 if U[j % 4] < 0 else 1) for j, x in enumerate(bridge))
    elif kind == "broken":
        bridge = (bridge[0] + F(1, 16), *bridge[1:])
    factors[0, l] = bridge
    return factors


def _mapping(root, n, l, scopes, tiny):
    """Public IDs and public labels indexed by their generator coordinates."""
    def stream(suffix):
        return random.Random(int.from_bytes(hashlib.sha256((root + "map/" + suffix).encode()).digest(), "big"))

    def shuffle(rng, count):
        values = list(range(count))
        rng.shuffle(values)
        return values

    size = str(n-l) + "/"
    sites = shuffle(stream(size + "sites/"), n)
    a, b = stream("L-labels/"), stream(size + "R-labels/")
    labels = [shuffle(a if i < l else b, 4) for i in range(n)]
    axes = stream(size + "axes/")
    reverse = [bool(axes.getrandbits(1)) if len(s) == 2 else False for s in scopes]
    order = shuffle(stream(size + "order/"), len(scopes))
    if tiny:
        # Make transposition consequential on both sides, deterministically.
        labels[0], labels[l] = [2, 3, 0, 1], [3, 1, 2, 0]
        reverse[-1] = True
    roles = {tag: sites[i] for tag, i in zip("AXYB", (0, 1, 2, l), strict=True)}
    return dict(sites=sites, labels=labels, reverse=reverse, order=order, roles=roles)


def _anonymous(n, factors, mapping):
    keys, out = list(factors), {}
    for j in mapping["order"]:
        scope = keys[j]
        axes = scope[::-1] if mapping["reverse"][j] else scope
        named = tuple(mapping["sites"][s] for s in axes)
        table = [None]*len(factors[scope])
        for labels, weight in zip(product(LABELS, repeat=len(scope)), factors[scope], strict=True):
            lookup = dict(zip(scope, labels, strict=True))
            index = 0
            for i in axes:
                index = 4*index + mapping["labels"][i][lookup[i]]
            table[index] = weight
        require(all(x is not None for x in table) and named not in out, "permutation collision")
        out[named] = table
    return _encode(n, out)


def _undo(raw, mapping, expected):
    """Pull back independently by public ID and public label, not by saved offsets."""
    n, tables = _parse(raw)
    names, labels, order = (mapping[k] for k in ("sites", "labels", "order"))
    require(sorted(names) == list(range(n)) and len(labels) == n
            and all(sorted(lab) == list(LABELS) for lab in labels), "mapping bijection")
    require(sorted(order) == list(range(len(expected))) and len(expected) == len(tables), "factor order")
    inverse = {public: private for private, public in enumerate(names)}
    ordered = list(expected)
    recovered = {}
    for k, (scope, values) in enumerate(tables.items()):
        ids = tuple(inverse[s] for s in scope)
        canonical = tuple(sorted(ids))
        require(canonical == ordered[order[k]] and (canonical != ids) == mapping["reverse"][order[k]],
                "axis/order reconstruction")
        if len(ids) == 1:
            val = tuple(values[j] for j in labels[ids[0]])
        else:
            i, j = canonical
            val = tuple(values[4*a+b if ids == canonical else 4*b+a]
                        for a, b in product(labels[i], labels[j]))
        require(val == expected[canonical] and canonical not in recovered, "tensor reconstruction")
        recovered[canonical] = val
    return {s: recovered[s] for s in ordered}


def _guard_report(union, l):
    """Conservative preflight for source ranges. Never filter or modify a draw."""
    # For each pair, maximize a mixed odds ratio over ordered columns, then rows.
    # Use common-denominator integers so comparison of odds is exact.
    best_num = best_den = 1
    for s, table in union.items():
        if len(s) == 1:
            continue
        den = math.lcm(*(x.denominator for x in table))
        amounts = [x.numerator * (den//x.denominator) for x in table]
        for a, b in combinations(LABELS, 2):
            ratios = [(amounts[4*a+j], amounts[4*b+j]) for j in LABELS]
            small = large = ratios[0]
            for p, q in ratios[1:]:
                if p*small[1] < q*small[0]:
                    small = p, q
                if p*large[1] > q*large[0]:
                    large = p, q
            num, divisor = large[0]*small[1], large[1]*small[0]
            if num*best_den > best_num*divisor:
                best_num, best_den = num, divisor
    odds = F(best_num, best_den)
    # ln(x) = 2 atanh((x-1)/(x+1)), truncate after term 16, bound tail geometrically.
    z = (odds-1)/(odds+1)
    log_hi = 2*(sum(z**j/j for j in range(1, 32, 2)) + z**33/(33*(1-z*z)))
    # A sufficient bound. The actual producer checks separate MPFR/Gram guards.
    padded = math.ceil((log_hi*(1 << 40) + 16 + 36)/(1 << 29))
    ranges = [max(t)/min(t) for t in union.values()]
    for col in {union[0, l][b::4] for b in LABELS}:
        unary = tuple(x*y for x, y in zip(union[0,], col, strict=True))
        ranges.append(max(unary)/min(unary))
    return dict(odds_max=odds, log_contrast_upper_ticks=math.ceil(log_hi*(1 << 40)),
                max_padded_charge_upper_units=padded, sufficient_weak_edge=padded < 2048,
                range_max_including_absorbed=max(ranges), range_guard=max(ranges) <= 16)


def _build(out, i, l, r, root, left, right, tilt, kind, tiny, before):
    n = l+r
    canonical = _plant(left, right, l, tilt, kind)
    mapping = _mapping(root, n, l, list(canonical), tiny)
    raw = _anonymous(n, canonical, mapping)
    # Match the objects the coordinator will actually write.
    out[f"{i}.uai"], out[f"{i}.uai.evid"] = raw, EVIDENCE
    out[f"{i}-map.json"] = pack(mapping)
    for role in "XY":
        out[f"{i}-{role}.json"] = query(mapping["roles"][role])
    inv = _undo(raw, json.loads(out[f"{i}-map.json"]), canonical)
    L = {s: t for s, t in inv.items() if max(s) < l}
    R = {tuple(k-l for k in s): t for s, t in inv.items() if min(s) >= l}
    # Undo the tilt by its exact inverse, independently of the forward multiplication.
    R[0,] = tuple(4*x/(7 if (j < 2) == (tilt == 1) else 1) for j, x in enumerate(R[0,]))
    require(R == right and len(inv) == len(L)+len(R)+1 and len(L) == len(left)
            and {s for s in L if L[s] != left[s]} <= {(0, 1), (0, 2)}, "paired law preservation")
    for a, b in product(LABELS, repeat=2):
        p = 4*a+b
        require(L[0, 1][p] == F(19 if (a % 2) == (b//2) else 13, 16)
                and L[0, 2][p] == F(19 if (a//2) == (b//2) else 13, 16), "direct contrast")
        if kind not in ("broken", "ratio"):
            require(inv[0, l][p] == L[0, 2][p], "bridge")
    require(all(mapping["roles"][name] == mapping["sites"][v]
                for name, v in zip("AXYB", (0, 1, 2, l), strict=True)), "role identity")
    for q in "XY":
        s = json.loads(out[f"{i}-{q}.json"])
        require(s == dict(kind="marginal", sites=[mapping["roles"][q]],
                          epsilon="1/200", delta="1/1000000"), "question identity")
    return dict(n=n, tilt=tilt, model_sha256=digest(raw), map_sha256=digest(out[f"{i}-map.json"]),
                ladder_sha256=before, canonical_left_sha256=digest(_encode(l, L)),
                canonical_right_sha256=digest(_encode(r, R)), bridge_sha256=digest(pack(inv[0, l])),
                left_labels_sha256=digest(pack(mapping["labels"][:l])),
                factors=len(inv), entries=sum(map(len, inv.values())), guards=_guard_report(inv, l))


def generate(salt):
    """Generate once for acquisition, or regenerate the same bytes for offline replay."""
    require(type(salt) is str and re.fullmatch("[0-9a-f]{32}", salt) is not None, "single salt")
    ladder = _engine()
    out, records = {}, {}
    cliques = {}
    for key in range(2):
        root = f"{PREFIX}{salt}/{key}/"
        cliques[key, "L"] = _clique(ladder, root+"L/", 32, 50)
        for r in (32, 96):
            cliques[key, r] = _clique(ladder, root+f"R/{r}/", r, 50)
    for i, (n, key, tilt) in enumerate(product((64, 128), (0, 1), (-1, 1))):
        r = n-32
        L, lhs = cliques[key, "L"]
        R, rhs = cliques[key, r]
        root = f"{PREFIX}{salt}/{key}/"
        rec = _build(out, i, 32, r, root, L, R, tilt, "primary", False, [lhs, rhs])
        require(rec["canonical_right_sha256"] == rhs, "entire right recovered")
        rec["key"] = key
        records[str(i)] = rec
    required_cardinality = dict(model_sha256=8, canonical_left_sha256=2,
                                canonical_right_sha256=4, bridge_sha256=1, map_sha256=4)
    for name, expected in required_cardinality.items():
        require(len({x[name] for x in records.values()}) == expected, name)
    for i in range(0, 8, 2):
        p, q = records[str(i)], records[str(i+1)]
        require(all(p[k] == q[k] for k in ("canonical_left_sha256", "canonical_right_sha256",
                                           "map_sha256", "ladder_sha256")), "opposite tilts")
        m = json.loads(out[f"{i}-map.json"])
        s, t = (_parse(out[f"{j}.uai"])[1] for j in (i, i+1))
        require(tuple(s) == tuple(t) and [scope for scope in s if s[scope] != t[scope]]
                == [(m["roles"]["B"],)], "only B unary differs")
        for target in "XY":
            require(out[f"{i}-{target}.json"] == out[f"{i+1}-{target}.json"], "tilt query")
    for i in range(4):
        p, q = records[str(i)], records[str(i+4)]
        require(p["canonical_left_sha256"] == q["canonical_left_sha256"]
                and p["left_labels_sha256"] == q["left_labels_sha256"]
                and p["canonical_right_sha256"] != q["canonical_right_sha256"], "size change")
    require(len({(out[paths(s)[0]], out[paths(s)[1]]) for s in schedule()}) == 16, "question count")
    out["invariants.json"] = pack(records)
    return out


def _enumerate(raw, mapping, broken):
    """Exact, original-world validation independent of the specialized solver."""
    n, tables = _parse(raw)
    roles = mapping["roles"]
    require(n == 6 and set(roles) == set("AXYB"), "tiny validation law")
    # Flatten using UAI last-index-fastest, directly in public coordinates.
    # Each denominator is common to all cells of one table, so the product
    # can be divided out once, after exact accumulation over ALL worlds.
    denom = 1
    lifted = []
    for scope, table in tables.items():
        d = math.lcm(*(x.denominator for x in table))
        lifted.append((scope, tuple(int(x*d) for x in table)))
        denom *= d
    masses = {q: [0]*4 for q in "XY"}
    z = worlds = 0
    for world in product(LABELS, repeat=n):
        value = 1
        for scope, entries in lifted:
            j = 0
            for s in scope:
                j = 4*j+world[s]
            value *= entries[j]
        for q in "XY":
            masses[q][world[roles[q]]] += value
        z += value
        worlds += 1
    require(z > 0 and worlds == 4096, "exact control")
    result = {q: [F(v, z) for v in totals] for q, totals in masses.items()}
    result.update(partition=F(z, denom), worlds=worlds, composition={})
    # Compare against a separately factored enumeration, in public labels.
    A, B = roles["A"], roles["B"]
    if (B, A) in tables:
        bridge = tables.pop((B, A))
        cols = [tuple(bridge[4*b:4*b+4]) for b in LABELS]
    else:
        bridge = tables.pop((A, B))
        cols = [tuple(bridge[b::4]) for b in LABELS]
    vectors = sorted(set(cols))
    require(len(vectors) == (3 if broken else 2), "column count")
    result["distinct_columns"] = len(vectors)
    if broken:
        return result
    classes = [[j for j in LABELS if cols[j] == col] for col in vectors]
    left = [roles[q] for q in "AXY"]
    right = sorted(set(range(n)) - set(left))

    def side(sites, vector=None):
        selected = [(s, t) for s, t in tables.items() if set(s) <= set(sites)]
        require(len(selected) == 6, "clique inventory")
        sums = {x: [0]*4 for x in sites}
        total = F(0)
        for config in product(LABELS, repeat=3):
            state = dict(zip(sites, config, strict=True))
            w = F(1) if vector is None else vector[state[A]]
            for s, values in selected:
                w *= values[state[s[0]]] if len(s) == 1 else values[4*state[s[0]] + state[s[1]]]
            for site in sites:
                sums[site][state[site]] += w
            total += w
        return total, {s: [v/total for v in acc] for s, acc in sums.items()}

    z0, first = side(left, vectors[0])
    z1, second = side(left, vectors[1])
    zr, remote = side(right)
    r = z1/z0
    t = sum(remote[B][j] for j in classes[1])
    h = t*r/(1-t+t*r)
    require(r == sum(first[A][j]*vectors[1][j]/vectors[0][j] for j in LABELS)
            and result["partition"] == zr*((1-t)*z0+t*z1), "normalizer identity")
    for q in "XY":
        p0, p1 = first[roles[q]], second[roles[q]]
        point = [(1-h)*x+h*y for x, y in zip(p0, p1, strict=True)]
        require(point == result[q] and sum(point) == 1, "direct vs conditional enumeration")
        result["composition"][q] = dict(
            p0=p0, p1=p1, a0=first[A], b=remote[B], f0=vectors[0], f1=vectors[1],
            classes=classes, r=r, t=t, h=h, point=point,
            naive_abs_error=[abs((1-t)*p0[j]+t*p1[j]-point[j]) for j in LABELS])
    return result


def fixtures():
    """All six tiny fixtures, their exact enumerations, no inference calls."""
    ladder = _engine()
    out, records, exact = {}, {}, {}
    root = "PGM-DENSE-QUERY-1/validation/"
    L, lhs = _clique(ladder, root+"disorder/L/", 3, 20)
    R, rhs = _clique(ladder, root+"disorder/R/", 3, 20)
    for i, kind in enumerate(("uniform", "uniform", "disorder", "disorder", "ratio", "broken")):
        tilt = -1 if i in (0, 2) else 1
        disorder = kind == "disorder"
        rec = _build(out, i, 3, 3, root+kind+"/",
                     L if disorder else _uniform(), R if disorder else _uniform(),
                     tilt, kind, True, [lhs, rhs] if disorder else None)
        records[str(i)] = rec
        mapping = json.loads(out[f"{i}-map.json"])
        exact[str(i)] = _enumerate(out[f"{i}.uai"], mapping, kind == "broken")
    for i in (0, 2):
        require(out[f"{i}-map.json"] == out[f"{i+1}-map.json"], "control map")
    require(len({x["model_sha256"] for x in records.values()}) == 6, "distinct fixtures")
    for j in LABELS:
        require(exact["0"]["X"][j] == exact["1"]["X"][j] == F(1, 4)
                and abs(exact["1"]["Y"][j]-exact["0"]["Y"][j]) == F(27, 2048)
                > F(1, 100), "analytic control")
    require(min(exact["4"]["composition"]["Y"]["naive_abs_error"]) == F(147, 20480)
            > F(1, 200), "nonuniform omission must exceed epsilon")
    out["invariants.json"] = pack(records)
    out["exact.json"] = pack(exact)
    return out
