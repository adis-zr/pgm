"""Frozen DENSE-QUERY-3 inventory. No inference imports or entropy draw.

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
Z = tuple(a*b for a, b in zip(U, W))
C = F(3, 16)
PREFIX = "PGM-DENSE-QUERY-3/"
ROWS = ((0, "X", "GAFHCP"), (0, "Y", "PCHFAG"), (1, "Y", "CPHAGF"), (1, "X", "FGAHPC"))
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
    for key, target, order in ROWS:
        require(sorted(order) == sorted("GAFHCP"), "arm inventory")
        for arm in order:
            rows.append(dict(slot=f"{len(rows):02d}", i=key, n=128, key=key,
                             tilt=1, target=target, arm=arm))
    require(len(rows) == len({(s["key"], s["target"], s["arm"]) for s in rows}) == 24,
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
    for arm in "HCPP":
        slot = f"c{len(out):02d}"
        out.append(dict(slot=slot, i=6, n=6, key=3, tilt=0, target="Y", arm=arm,
                        kind="kill" if slot == "c15" else "normal"))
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
    weak = F(1, 32) if kind != "broken" else F(0)
    main = F(1, 2) if kind == "wide" else C
    bridge = tuple(1 + main*U[a]*U[b] + weak*W[a]*W[b] + Z[a]*Z[b]/F(16)
                   for a, b in product(LABELS, repeat=2))
    if kind == "ratio":  # tiny validation only
        bridge = tuple(x*(8 if U[j % 4] < 0 else 1) for j, x in enumerate(bridge))
    if kind == "wide":  # validation-only wide incident enclosure, no tilt
        for site in (l+1, l+2):
            factors[l, site] = tuple(1 + F(15, 64)*u*v for u, v in product(U, repeat=2))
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
    absorbed = []
    for b in LABELS:
        unary = tuple(x*y for x, y in zip(union[0,], union[0, l][b::4], strict=True))
        absorbed.append(max(unary)/min(unary))
    return dict(odds_max=odds, log_contrast_upper_ticks=math.ceil(log_hi*(1 << 40)),
                max_padded_charge_upper_units=padded, sufficient_weak_edge=padded < 2048,
                source_range_max=max(ranges), absorbed_unary_ranges=absorbed,
                range_max_including_absorbed=max(ranges+absorbed), range_guard=max(ranges+absorbed) <= 16)


def _bridge_check(table, kind):
    """Independent XOR table, Walsh eigenvectors and mixed cross-ratios."""
    first = {"broken": (40, 36, 24, 28), "wide": (51, 45, 15, 17)}.get(
        kind, (41, 35, 25, 27))
    scales = [1, 1, 8, 8] if kind == "ratio" else [1]*4
    k = [[table[4*i+j]/scales[j] for j in LABELS] for i in LABELS]
    require(all(k[i][j] == F(first[i ^ j], 32) for i, j in product(LABELS, repeat=2)), "Walsh table")
    vecs = [(1,)*4, U, Z, W]
    eigen = [F(4), F(2) if kind == "wide" else F(3, 4), F(1, 4),
             F(0) if kind == "broken" else F(1, 8)]
    for a, b in product(LABELS, repeat=2):
        require(sum(x*y for x, y in zip(vecs[a], vecs[b])) == 4*(a == b), "basis")
        require(sum(k[a][i]*vecs[b][i] for i in LABELS) == eigen[b]*vecs[b][a], "eigenpair")
    rank = sum(v != 0 for v in eigen)
    det = math.prod(eigen)*math.prod(scales)
    odds = max(k[a][j]*k[b][m]/(k[a][m]*k[b][j]) for a,b,j,m in product(LABELS, repeat=4))
    require(len({table[j::4] for j in LABELS}) == 4, "distinct columns")
    if kind == "wide":
        require(rank == 4 and det == F(1, 4) and odds == F(51, 15)**2, "amplified K")
    elif kind != "broken":
        require(rank == 4 and det == F(3, 32)*math.prod(scales)
                and odds == F(41, 25)**2, "bridge identity")
    else:
        require(rank == 3 and det == 0, "rank deficient")
    return dict(rank=rank, determinant=det, max_cross_ratio=odds,
                unscaled_singular_values=eigen, scales=scales)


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
    if kind == "wide":
        require(not tilt and R[0,] == (1,)*4 and R[1, 2] == (1,)*16, "flat detached right")
        for j in (1, 2):
            require(R[0, j] == tuple(F(79 if (a//2) == (b//2) else 49, 64)
                                   for a, b in product(LABELS, repeat=2)), "incident contrast")
            R[0, j] = (F(1),)*16
    else:
        R[0,] = tuple(4*x/(7 if (j < 2) == (tilt == 1) else 1) for j, x in enumerate(R[0,]))
    edited = {(0, 1), (0, 2)}
    require(R == right and len(inv) == len(L)+len(R)+1 and len(L) == len(left)
            and {s for s in L if L[s] != left[s]} <= edited, "paired law preservation")
    for a, b in product(LABELS, repeat=2):
        p = 4*a+b
        ax = F(19 if (a % 2) == (b//2) else 13, 16)
        require(L[0, 1][p] == ax and L[0, 2][p] == F(19 if (a//2) == (b//2) else 13, 16),
                "direct contrast")
    kinfo = _bridge_check(inv[0, l], kind)
    require(all(mapping["roles"][name] == mapping["sites"][v]
                for name, v in zip("AXYB", (0, 1, 2, l), strict=True)), "role identity")
    for q in "XY":
        s = json.loads(out[f"{i}-{q}.json"])
        require(s == dict(kind="marginal", sites=[mapping["roles"][q]],
                          epsilon="1/200", delta="1/1000000"), "question identity")
    geometry = _geometry(raw, mapping, l)
    return dict(n=n, tilt=tilt, kind=kind, bridge=kinfo, geometry=geometry,
                model_sha256=digest(raw), map_sha256=digest(out[f"{i}-map.json"]),
                ladder_sha256=before, canonical_left_sha256=digest(_encode(l, L)),
                untilted_right_sha256=digest(_encode(r, R)), bridge_sha256=digest(pack(inv[0, l])),
                left_labels_sha256=digest(pack(mapping["labels"][:l])),
                factors=len(inv), entries=sum(map(len, inv.values())), guards=_guard_report(inv, l))


def _geometry(raw, mapping, l):
    """Check the public graph, avoiding any private axis or factor order."""
    n, tables = _parse(raw)
    neighbors = [set() for _ in range(n)]
    for scope in tables:
        if len(scope) == 2:
            a, b = scope
            require(a not in neighbors[b], "repeated edge")
            neighbors[a].add(b)
            neighbors[b].add(a)
    roles = mapping["roles"]
    a, x, y, b = [roles[q] for q in "AXYB"]
    side = set(neighbors[x]) | {x}
    other = set(range(n))-side
    require(len(side) == l and {a,x,y} <= side and b in other, "public orientation")
    for j, adj in enumerate(neighbors):
        clique = side if j in side else other
        require((j,) in tables and adj == (clique - {j}) | {a:{b}, b:{a}}.get(j, set()),
                "public graph")
    def distance(start):
        d, queue = {start:0}, [start]
        for v in queue:
            for u in neighbors[v]:
                if u not in d:
                    d[u] = d[v]+1
                    queue.append(u)
        return d
    dx, dy = map(distance, (x, y))
    require(len(neighbors[x]) == len(neighbors[y]) == l-1 and
            (dx[a], dx[b]) == (dy[a], dy[b]) == (1, 2) and
            all(dx[i] == dy[i] for i in range(n) if i not in (x, y)), "target geometry")
    return dict(target_degree=l-1, target_to_A=1, target_to_B=2,
                left_size=l, right_size=n-l, bridge_scope=[b,a] if (b,a) in tables else [a,b])


def generate(salt):
    """Generate once for acquisition, or regenerate the same bytes for offline replay."""
    require(type(salt) is str and re.fullmatch("[0-9a-f]{32}", salt) is not None, "single salt")
    ladder = _engine()
    out, records = {}, {}
    for key in (0, 1):
        root = f"{PREFIX}{salt}/{key}/"
        L, lhs = _clique(ladder, root+"L/", 32, 50)
        R, rhs = _clique(ladder, root+"R/96/", 96, 50)
        rec = _build(out, key, 32, 96, root, L, R, 1, "primary", False, [lhs, rhs])
        require(rec["untilted_right_sha256"] == rhs, "entire right recovered")
        rec["key"] = key
        records[str(key)] = rec
    for name, expected in (("model_sha256", 2), ("canonical_left_sha256", 2),
                           ("untilted_right_sha256", 2), ("bridge_sha256", 1), ("map_sha256", 2)):
        require(len({x[name] for x in records.values()}) == expected, name)
    require(len({(out[paths(s)[0]], out[paths(s)[1]]) for s in schedule()}) == 4, "question count")
    # Independently reconstruct all primary stream outputs and public factors.
    for key in (0, 1):
        _regenerate(salt, key, out, records[str(key)])
    out["invariants.json"] = pack(records)
    return out


def _enumerate(raw, mapping):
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
    joint = {q: [[0]*4 for _ in LABELS] for q in "XY"}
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
            joint[q][world[roles["B"]]][world[roles[q]]] += value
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
    require(len(vectors) == 4, "column count")
    result["distinct_columns"] = len(vectors)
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

    left_laws = [side(left, vec) for vec in vectors]
    z_left = [v[0] for v in left_laws]
    a = left_laws[0][1][A]
    zr, remote = side(right)
    r = [den/z_left[0] for den in z_left]
    labels = [g[0] for g in classes]
    t = [remote[B][j] for j in labels]
    correction = sum(x*y for x, y in zip(r, t))
    h = [x*y/correction for x, y in zip(r, t)]
    require(min(t+r+h) > 0 and sum(t) == sum(h) == 1, "positive normalized weighting")
    require(r == [sum(a[j]*column[j]/vectors[0][j] for j in LABELS) for column in vectors]
            and result["partition"] == zr*z_left[0]*correction, "normalizer identity")
    result.update(Z_left=z_left, Z_right=zr)
    for q in "XY":
        p = [law[1][roles[q]] for law in left_laws]
        conditioned = [joint[q][j] for j in labels]
        require(h == [F(sum(row), z) for row in conditioned] and
                p == [[F(x, sum(row)) for x in row] for row in conditioned], "all conditional responses")
        point = [sum(h[j]*p[j][i] for j in LABELS) for i in LABELS]
        require(point == result[q] and sum(point) == 1, "direct vs conditional enumeration")
        result["composition"][q] = dict(
            p=p, a=a, b=remote[B], f=vectors, classes=classes, r=r, t=t, h=h, point=point,
            naive_abs_error=[abs(sum(t[j]*p[j][i] for j in LABELS)-point[i]) for i in LABELS])
    return result


def fixtures():
    """All seven tiny fixtures, their exact enumerations, no inference calls."""
    ladder = _engine()
    out, records, exact = {}, {}, {}
    root = "PGM-DENSE-QUERY-3/validation/"
    L, lhs = _clique(ladder, root+"disorder/L/", 3, 20)
    R, rhs = _clique(ladder, root+"disorder/R/", 3, 20)
    for i, kind in enumerate(("uniform", "uniform", "disorder", "disorder", "ratio", "broken",
                              "wide")):
        tilt = 0 if i == 6 else -1 if i in (0, 2) else 1
        disorder = kind == "disorder"
        stream = {"ratio": "uniform"}.get(kind, kind)
        rec = _build(out, i, 3, 3, root+stream+"/",
                     L if disorder else _uniform(), R if disorder else _uniform(),
                     tilt, kind, True, [lhs, rhs] if disorder else None)
        records[str(i)] = rec
        mapping = json.loads(out[f"{i}-map.json"])
        exact[str(i)] = _enumerate(out[f"{i}.uai"], mapping)
    for i in (0, 2):
        require(out[f"{i}-map.json"] == out[f"{i+1}-map.json"], "control map")
    require(len({x["model_sha256"] for x in records.values()}) == 7, "distinct fixtures")
    require(out["1-map.json"] == out["4-map.json"], "aligned controls")
    for model in ("0", "1"):
        label = json.loads(out[f"{model}-map.json"])["labels"]
        for q, site, coefficient, character in (("X", 1, F(3, 2048), W), ("Y", 2, F(9, 1024), U)):
            responses = exact[model]["composition"][q]
            for b, j in product(LABELS, repeat=2):
                column = responses["classes"].index([label[3][b]])
                require(responses["p"][column][label[site][j]] == F(1, 4)+coefficient*character[b]*U[j],
                        "Walsh conditional "+q)
    for j in LABELS:
        require(exact["0"]["X"][j] == exact["1"]["X"][j] == F(1, 4)
                and abs(exact["1"]["Y"][j]-exact["0"]["Y"][j]) == F(27, 2048)
                > F(1, 100), "analytic control")
    y = exact["4"]["composition"]["Y"]
    negative = json.loads(out["4-map.json"])["labels"][3][2:]
    group = [y["classes"].index([b]) for b in negative]
    require(sum(y["t"][j] for j in group) == F(1, 8)
            and sum(y["h"][j] for j in group) == F(8, 15)
            and set(y["naive_abs_error"]) == {F(147, 20480)}
            and F(147, 20480) > F(1, 200), "unequal normalizers")
    wide = exact["6"]
    wy = wide["composition"]["Y"]
    labels = json.loads(out["6-map.json"])["labels"]
    for b, j in product(LABELS, repeat=2):
        col = wy["classes"].index([labels[3][b]])
        require(wy["p"][col][labels[2][j]] == F(1,4)+F(3,128)*U[b]*U[j],
                "wide conditional response")
    require(wide["partition"] == 4096 and wide["Z_right"] == 64 and wide["Z_left"] == [64]*4
            and wide["Y"] == wy["t"] == [F(1,4)]*4, "wide normalization")
    lo, hi = F(49**2, 49**2+3*79**2), F(79**2, 79**2+3*49**2)
    # Maximize either same-sign group sum subject to four identical bounds.
    shift = F(3,128)*(2*min(2*hi, 1-2*lo)-1)
    require(shift > F(1,200), "wide gate 1 even with exact local information")
    wide["analytic"] = dict(incident=[lo, hi], gate1_min_radius=shift)
    out["invariants.json"] = pack(records)
    out["exact.json"] = pack(exact)
    return out


def _regenerate(salt, key, files, rec):
    """Stream-by-stream independent crosscheck without the forward generator.

    CPython and libm are part of the pinned transformation. The direct integer
    quotient below rounds represented exponentials ties-up, as in the ladder.
    """
    def rng(suffix):
        text = "PGM-DENSE-QUERY-3/%s/%d/%s" % (salt, key, suffix)
        return random.Random(int(hashlib.sha256(text.encode("utf-8")).hexdigest(), 16))

    def permute(stream, size):
        p = list(range(size))
        for end in reversed(range(1, size)):
            j = stream.randrange(end+1)
            p[j], p[end] = p[end], p[j]
        return p

    def rounded(x):
        a, b = math.exp(x).as_integer_ratio()
        return F(max(1, ((a << 25) + b)//(2*b)), 1 << 24)

    def clique(size, suffix):
        stream = rng(suffix)
        def draw():
            return stream.randrange(8193)-4096
        blocks = {(j,): tuple(rounded(draw()/40960) for _ in range(4)) for j in range(size)}
        strength = 0.5/math.sqrt(size-1)
        for i in range(size):
            for j in range(i+1, size):
                noise = [draw() for _ in range(16)]
                centered = [16*cell - 4*sum(noise[h & 12:(h & 12)+4])
                            - 4*sum(noise[h % 4::4]) + sum(noise)
                            for h, cell in enumerate(noise)]
                blocks[i, j] = tuple(rounded(strength*(x/65536)) for x in centered)
        return blocks

    left, right = clique(32, "L/"), clique(96, "R/96/")
    require([digest(_encode(32, left)), digest(_encode(96, right))] == rec["ladder_sha256"],
            "regenerated clique hashes")
    left[0, 1] = tuple(F((19, 13)[(a % 2) ^ (x//2)], 16) for a,x in product(LABELS, repeat=2))
    left[0, 2] = tuple(F((19, 13)[(a//2) ^ (y//2)], 16) for a,y in product(LABELS, repeat=2))
    right[0,] = tuple(e*k/4 for e,k in zip(right[0,], [7,7,1,1], strict=True))
    left.update({tuple(32+j for j in s): row for s, row in right.items()})
    left[0, 32] = tuple(F((41,35,25,27)[a ^ b],32) for a,b in product(LABELS, repeat=2))
    scopes = list(left)
    axes = rng("map/96/axes/")
    reverse = [len(s)==2 and bool(axes.getrandbits(1)) for s in scopes]
    ids = permute(rng("map/96/sites/"), 128)
    order = permute(rng("map/96/order/"), len(scopes))
    l, r = rng("map/L-labels/"), rng("map/96/R-labels/")
    labels = [permute(l if j < 32 else r, 4) for j in range(128)]
    roles = dict(A=ids[0], X=ids[1], Y=ids[2], B=ids[32])
    require(json.loads(files[f"{key}-map.json"]) ==
            dict(sites=ids, labels=labels, roles=roles, order=order, reverse=reverse),
            "regenerated map")
    public = {}
    for k in order:
        scope = scopes[k]
        table = left[scope]
        axes_ = tuple(reversed(scope)) if reverse[k] else scope
        values = []
        for public_config in product(range(4), repeat=len(scope)):
            # Visit public flat cells, resolving private coordinates by inverse lookup.
            offset = 0
            for site in scope:
                offset = 4*offset + labels[site].index(public_config[axes_.index(site)])
            values.append(table[offset])
        public[tuple(ids[j] for j in axes_)] = values
    require(files[f"{key}.uai"] == _encode(128, public) and files[f"{key}.uai.evid"] == b"0 \n",
            "regenerated public bytes")
    for q in "XY":
        req = json.loads(files[f"{key}-{q}.json"])
        require(req == {"kind":"marginal", "sites":[roles[q]], "epsilon":"1/200",
                        "delta":"1/1000000"}, "regenerated question")


def compare(root):
    """Qualify cold validation records after independent audit, preserving every loss."""
    def read(path):
        return json.loads(path.read_bytes())

    samples = []
    exact = read(root/'inputs/exact.json')
    require(read(root/'plan.json')['controls'] == controls(), 'tiny inventory')
    resumed = 0
    for r in controls():
        folder = root/'slots'/r['slot']
        u = read(folder/'audit.json')
        sup = read(folder/'supervision.json')
        require(read(folder/'audit_supervision.json')['ok'], 'audit supervision')
        require(not read(folder/'cost.json')['discrepancies'], 'work')
        if r['kind'] == 'kill':
            require((folder/'dispatch.json').is_file() and u['disposition'] == 'INTERRUPTED'
                    and not u['complete'] and not sup['ok'] and sup['exit'] < 0, 'killed prefix')
            samples.append(dict(slot=r['slot'], reason=u['reason'], credited=False))
            continue
        d = read(folder/'answer.json')
        require(sup['ok'], 'cold supervision')
        if r['kind'] != 'normal':
            reason = 'UNSUPPORTED: requires full rank bridge' if r['kind'] == 'unsupported' else 'DEADLINE:'
            require(not d['answers'] and not u['complete'] and d['outcome'] == 'REFUSE'
                    and d['reason'].startswith(reason), 'control refusal')
            samples.append(dict(slot=r['slot'], reason=d['reason'], credited=False))
            continue
        if d['outcome'] == 'REFUSE' and r['i'] in (2,3,4) and r['arm'] != 'G':
            require(not d['answers'] and not u['complete'] and u['verified'] and
                    d['reason'].startswith(('FIELD_REFUSED:', 'INCONCLUSIVE:')), 'optional safe refusal')
            samples.append(dict(slot=r['slot'], reason=d['reason'], credited=False))
            continue
        truth = list(map(F, exact[str(r['i'])][r['target']]))
        answers = sorted(d['answers'], key=lambda x: x['state'])
        require(d['outcome'] == 'COMPLETE' and [a['state'] for a in answers] == list(LABELS) and
                all(F(a['lo']) <= p <= F(a['hi']) and abs(F(a['point'])-p) <= F(1,200)
                    for a,p in zip(answers, truth, strict=True)), 'tiny truth '+r['slot'])
        total = sum(F(a['point']) for a in answers)
        require((u['complete'] and u['verified'] and total == 1) or
                (r['arm'] == 'G' and u['fields'][0]['exact'] and total != 1 and
                 not u['complete']), 'publication')
        if r['arm'] == 'F':
            require('R' in d['calls'] and d['level'] == 2, 'mandatory remote solve')
        if r['arm'] == 'A' and r['i'] == 1 and r['target'] == 'X':
            require('R' not in d['calls'] and u['first'] in (0,1), 'early A stop')
        if r['arm'] in 'HCP':
            require([g['level'] for g in d['gates'][:3]] == [0,1,2] and
                    d['gates'][2]['counts'] == [8192]*4+[256], 'progressive launch')
            resumed += len(d['actions'])
        samples.append(dict(slot=r['slot'], grade=d['guarantee'], sum=total,
                       truth=truth, answers=answers, max_error=max(abs(F(a['point'])-p)
                       for a,p in zip(answers,truth, strict=True)), first=u['first'],
                       refinements=len(d.get('actions',[])), credited=u['complete']))
    require(resumed >= 1, 'no audited progressive resumption')
    return samples
