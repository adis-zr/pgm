"""Signed, field-uniform mixing bound for positive four-state pair models.

Specialization of the accepted rowgap construction and FM44/FM45 proposal
and checker to single sites. The floating eigensolver supplies *only* a
proposal. All quantities deciding the margin are rational or integral,
including the Gram residual allowance. The sampler uses margin / n.
"""
from fractions import Fraction as F
from itertools import product
import math
import time

import gmpy2 as gp
import numpy as np

from .spectral_replay import verify  # independent optional audit

T = 1 << 40
H = 8192
DGRID = 2048
MESH = 8


def _require(ok, message):
    if not ok:
        raise ValueError(message)


def _poll(deadline):
    if not time.monotonic() < deadline:
        raise TimeoutError('field spectral construction deadline')


def _interaction(cards, free, tabs, deadline):
    n = len(free)
    _require(1 <= n <= 128 and len(set(free)) == n
             and all(0 <= i < len(cards) and cards[i] == 4 for i in free),
             'four-state singleton model required')
    blocks = {i: slice(4*j, 4*j+4) for j, i in enumerate(free)}
    A = np.zeros((4*n, 4*n), dtype=np.int64)
    # MPFR nearest rounding in the admitted log range has error well under
    # 2 ticks, including rational conversion. Double centering multiplies
    # the error bound by four, and integer floor adds at most one tick.
    with gp.context(precision=100, round=gp.RoundToNearest):
        for scope, table in tabs.items():
            _poll(deadline)
            _require(len(scope) in (1, 2) and all(i in blocks for i in scope)
                     and table.shape == (4,) * len(scope), 'field table domain')
            if len(scope) == 1:
                continue  # fields have no effect on this uniform certificate
            i, j = scope
            _require(i < j, 'canonical pair required')
            ticks = []
            for x in table.flat:
                _require(x > 0, 'non-positive interaction')
                q = gp.mpq(x.numerator, x.denominator)
                raw = gp.log(gp.mpfr(q)) * T
                tick = int(gp.rint(raw))
                _require(abs(tick) <= 600*T, 'log range')
                # Avoid an ambiguous nearest tick on independent replay.
                _require(abs(raw - tick) < 0.5 - 2.0**-40, 'ambiguous log tick')
                ticks.append(tick)
            a = np.asarray(ticks, np.int64).reshape(4, 4)
            b = (16*a - 4*a.sum(1)[:, None] - 4*a.sum(0)[None, :] + a.sum()) // 16
            A[blocks[i], blocks[j]] = b
            A[blocks[j], blocks[i]] = b.T
    return A


def _charges(u):
    """FM45 sharp debit and the part shared with the row-specific debit."""
    d = F(u, DGRID)
    q = d/4
    E = (1 + d/2)/(1 - d/2)
    k2 = d*d/(4 - d*d) * (1 + q)/(1 - q)
    common = q**3 + q*q*k2/(1 - q*q*E)
    # Four-state constant is sqrt(81/256), rounded strictly upward as
    # in the accepted certificate. Oscillation bounds are from FM45 OSC.
    osc = (730 if 4*u <= DGRID else 740 if 20*u <= 7*DGRID else
           760 if 2*u <= DGRID else 800 if 4*u <= 3*DGRID else 860)
    h = min(d*d/8, F(5626, 10000)*(E - 1)**2/8, d*d*F(osc, 10000))
    return math.ceil(T*(common+h)), math.ceil(T*common)


def _grid():
    # Vertices of every simplex/coordinate-box intersection, with every
    # unordered neighboring pair including the diagonal.
    verts = np.array([v for v in product(range(MESH+1), repeat=4)
                      if sum(v) == MESH], np.int64)
    close = np.max(np.abs(verts[:, None, :] - verts[None, :, :]), axis=2) <= 1
    left, right = np.where(np.triu(close))
    return verts, left, right


def _directional(z, delta, grid):
    """Maximize the fourth-power convex envelope over unknown row laws."""
    verts, left, right = grid
    avg = np.einsum('va,eab->evb', verts, z)
    residual = MESH*z[:, None, :, :] - avg[:, :, None, :]
    # One coarse tick per entry covers log ingest and rounding. Four
    # entries enter a contrast minus the convex combination of contrasts.
    heights = (np.ptp(residual, axis=-1) + MESH - 1)//MESH + 4
    extra = (H*delta*delta + 8*DGRID**2 - 1)//(8*DGRID**2)
    heights += extra[:, None, None]
    _require(int(heights.max()) <= 4500, 'row width range')
    # Nonnegative integer sums bounded by 2*MESH*4500**4 < 2**63.
    fourth = heights**4
    s = np.einsum('pa,epa->ep', verts[left], fourth[:, right, :])
    s += np.einsum('pa,epa->ep', verts[right], fourth[:, left, :])
    return s.max(axis=1)


def _site_charges(A, idx, deadline):
    n = len(idx)
    i, j = np.triu_indices(n, 1)
    a = A[idx[i, :, None], idx[j, None, :]]
    _require(int(np.abs(a).max(initial=0)) <= T, 'centered table range')
    # Four log allowances per mixed contrast. Charge even missing pairs.
    span = np.ptp(a[:, :, None, :] - a[:, None, :, :], axis=-1).max((1, 2))
    delta = (span + 36 + T//DGRID - 1)//(T//DGRID)
    _require(not (delta >= DGRID).any(), 'non-weak edge')
    z = (a + T//(2*H))//(T//H)
    fees = {int(u): _charges(int(u)) for u in np.unique(delta)}
    pays = np.array([fees[int(u)][0] for u in delta], np.int64)
    candidates = np.flatnonzero(delta <= DGRID//2)
    grid = _grid()
    for start in range(0, len(candidates), 32):
        _poll(deadline)
        batch = candidates[start:start+32]
        z0, d = z[batch], delta[batch]
        # Both orientations are valid operator bounds. Transposition gives
        # the adjoint, so the smaller charge can be used at BOTH endpoints.
        sizes = np.minimum(_directional(z0, d, grid),
                           _directional(z0.transpose(0, 2, 1), d, grid))
        for edge, u, size in zip(batch, d, sizes, strict=True):
            u = int(u)
            num = (T*6*DGRID)**2 * int(size)
            den = (8*(6*DGRID-u)*H*H)**2 * 2*MESH
            root = math.isqrt(num//den)
            first = root + (root*root*den < num)
            pays[edge] = min(int(pays[edge]), first + fees[u][1])
    sums = np.zeros(n, dtype=np.int64)
    np.add.at(sums, i, pays)
    np.add.at(sums, j, pays)
    return list(map(int, sums))


def _propose(A, idx, costs, deadline):
    """FM45 floating fit, specialized to six contrasts per singleton."""
    n = len(idx)
    scale = np.full(len(A), math.sqrt(0.5))
    H0 = (A/T * scale) * scale[:, None]
    H0.flat[::len(H0)+1] += np.repeat(np.asarray(costs, dtype=float)/T, 4)
    _poll(deadline)
    eig, vectors = np.linalg.eigh(H0)
    top = eig[-1]
    factor = (vectors * np.sqrt(np.maximum(top-eig, 0))) / scale[:, None]
    if not (-.07 < 1-top < .17 and len(A) <= 320):
        return factor, 1

    a, b = np.triu_indices(4, 1)
    D = (np.eye(4)[a] - np.eye(4)[b])/scale[:4]
    G = (D[:, :, None]*D[:, None, :]).reshape(6, -1)/4
    trace = G.reshape(6, 4, 4).trace(axis1=1, axis2=2)
    rate = np.linalg.norm(G, 2)**-2
    dual = np.zeros((n, 6))
    block = (idx[:, :, None], idx[:, None, :])
    X = H0.copy()
    best = math.inf
    for step in range(24):
        _poll(deadline)
        if step:
            eig, vectors = np.linalg.eigh(X)
        top = eig[-1]
        if top < best:
            best = top
            factor = (vectors * np.sqrt(np.maximum(top-eig, 0))) / scale[:, None]
        # Spectral gradient followed by the dual projection iteration.
        p = np.exp(120 * (eig - top))
        p /= p.sum()
        mask = p > 1e-9
        V = vectors[:, mask][idx]
        grad = (V*p[mask]) @ V.transpose(0, 2, 1)
        U = (H0[block] - X[block] + .015*len(H0)*grad).reshape(n, -1)
        for _ in range(12):
            dual[:] = np.maximum(0, dual + rate*(U-dual@G)@G.T)
        W = U - dual@G
        shift = np.maximum(0, ((W@G.T)/trace).max(axis=1))
        X[block] = H0[block] - (W.reshape(grad.shape) - shift[:, None, None]*np.eye(4))
    return factor, 24


def _bound(A, idx, costs, L):
    """Integer Gram certificate. Never trust eigenvalues or fit feasibility."""
    n = len(A)
    _require(n <= 512 and L.shape == (n, n) and L.dtype == np.int64
             and int(L.min()) >= -(1 << 21) and int(L.max()) <= 1 << 21,
             'Gram range')
    # Each Gram dot product <= 2**51 in absolute value. Replace diagonal
    # blocks by their exact Gram blocks plus row residual sums to obtain
    # D-A = LL' + a symmetric diagonally dominant PSD correction.
    P = L @ L.T
    Z = P + A
    block = (idx[:, :, None], idx[:, None, :])
    Z[block] = 0
    err = np.abs(Z)
    _require(int(err.max())*n < 1 << 61, 'Gram residual range')
    pads = err.sum(1) + 9*n
    B = P[block]
    diag = np.diagonal(B, axis1=1, axis2=2) + pads[idx]
    diameter = (diag[:, :, None] + diag[:, None, :] - 2*B)
    # Only distinct states pay two row allowances.
    a, b = np.triu_indices(4, 1)
    diameters = diameter[:, a, b].max(axis=1)
    scores = [int(d) + 4*c for d, c in zip(diameters, costs, strict=True)]
    margin = F(4*T-max(scores), 4*T)
    proof = dict(mode='rowgeom', mesh=MESH, m=str(margin), margin=float(margin),
                 max_pad=int(pads.max()), score_ticks=scores, cost_ticks=costs)
    return margin, proof


def construct(cards, free, tabs, deadline=math.inf):
    """Consume exact, canonical, evidence-reduced tables in original IDs.

    Return a positive margin, exact proof, Gram witness and work details.
    ValueError indicates a local refusal. Deadline is absolute monotonic.
    """
    start = time.monotonic()
    _poll(deadline)
    A = _interaction(cards, free, tabs, deadline)
    idx = np.arange(len(A)).reshape(-1, 4)
    costs = _site_charges(A, idx, deadline)
    _require(max(costs) < T, 'local penalties alone')
    at = time.monotonic()
    try:
        factor, solves = _propose(A, idx, costs, deadline)
    except np.linalg.LinAlgError as exc:
        raise ValueError('Gram fit failure') from exc
    _require(np.isfinite(factor).all() and np.abs(factor).max() <= 2, 'proposal range')
    L = np.rint(factor * (1 << 20)).astype(np.int64)
    _poll(deadline)
    ready = time.monotonic()
    margin, proof = _bound(A, idx, costs, L)
    _require(margin > 0, 'no positive gap')
    _poll(deadline)
    stats = dict(row_build_s=at-start, fit_s=ready-at, check_s=time.monotonic()-ready,
                 pairs=len(free)*(len(free)-1)//2, dimension=len(A), eigensolves=solves)
    return margin, proof, {'L': L.astype(np.int32)}, stats
