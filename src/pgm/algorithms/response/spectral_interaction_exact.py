"""Experimental exact-integer construction of the existing spectral matrix.

The automatic response route may select this constructor after conservative
ledger admission. It uses the unchanged
spectral_witness logarithm enclosures and reproduces its rational centering and
pair accumulation over a common denominator. It does not alter the spectral
condition, positivity/arity domain, factor occurrences, or proof procedure.

Like spectral_witness.build_interaction, a supplied reservation transaction
owns the returned matrix token, including its bounded construction metadata.
A standalone call returns arrays and metadata with its temporary ledger
released; the caller must admit their subsequent use. certify transfers the
retained fields and a separate construction-record charge to its witness owner.
"""
from fractions import Fraction as F

import numpy as np

from pgm.algorithms.quotient import coarse_envelope as CE
from pgm.algorithms.quotient import reservation as RV
from pgm.algorithms.response import spectral_witness as SW


GRID = 1 << SW.GRID_BITS
METHOD = "exact-grid-integer-centering/1"


def _grid_integer(value):
    """Exact numerator on the existing logarithm grid; no rounding is allowed."""
    denominator = value.denominator
    if denominator > GRID or denominator & (denominator - 1):
        raise SW.RefusedSpectral("LOG_GRID", "log endpoint is not on the declared dyadic grid")
    return value.numerator << (SW.GRID_BITS - (denominator.bit_length() - 1))


def build_interaction(M, budget, clock, cache=None, txn=None, *,
                      _adaptive=False, _follow_on_bytes=0):
    """Build the same A_lo/A_hi/h as SW.build_interaction, experimentally.

    All log calls and advisory-field additions retain their source order.
    Centered entries and repeated-pair sums use exact signed integers. The
    only Fraction conversion of an accumulated entry is its final outward
    binary64 conversion. Counts describe completed construction, not seconds.
    The internal adaptive mode can preselect legacy before logarithms or
    matrix allocation; it never retries after integer construction starts.
    """
    t0 = CE.tnow()
    own_txn = txn is None
    if own_txn:
        txn = RV.Txn(budget, clock, "integer spectral build")
        txn.__enter__()
    own_cache = cache is None
    if own_cache:
        cache = SW.LogCache(budget, clock, txn=txn)
    def legacy(reason, admission):
        rec = SW.build_interaction(M, budget, clock, cache, txn=txn)
        rec['construction'] = dict(method=SW.LEGACY_INTERACTION_METHOD, completed=True,
                                   selection_reason=reason, admission=admission)
        if own_cache:
            cache.release()
        if own_txn:
            txn.release(rec['token'])
            rec['token'] = None
            txn.__exit__(None, None, None)
        return rec
    try:
        clock.poll("integer spectral witness: entry")
        n = len(M.cards)
        metadata_bytes = 8192 + 256 * (n + len(M.factors))
        available = budget.cap-budget.live if budget is not None else None
        if _adaptive and available is not None and metadata_bytes > available:
            return legacy('legacy preselected: integer metadata does not fit',
                          dict(available_bytes=available, metadata_bytes=metadata_bytes,
                               integer_peak_upper_bytes=None, integer_started=False))
        meta = txn.reserve(metadata_bytes,
                           "integer spectral witness: source indexes and counts")
        cards = list(M.cards)
        off = [0]
        for card in cards:
            off.append(off[-1] + card)
        D = off[-1]
        checked = 0
        max_value_bits = 1
        for sc, vals in M.factors:
            if len(sc) >= 3:
                raise SW.RefusedSpectral("ARITY", "a factor of arity %d is outside the pairwise class" % len(sc))
            for value in vals:
                q = F(value)
                if q <= 0:
                    raise SW.RefusedSpectral("HARD_ZERO", "a factor value is zero: the log interaction is undefined (hard zero)")
                max_value_bits = max(max_value_bits, q.numerator.bit_length(), q.denominator.bit_length())
                checked += 1
                if (checked & 255) == 255:
                    clock.poll("integer spectral witness: positivity scan (%d values)" % checked)
        for i in range(n):
            for value in M.psi[i]:
                q = F(value)
                if q <= 0:
                    raise SW.RefusedSpectral("HARD_ZERO", "a unary weight is zero (hard zero)")
                max_value_bits = max(max_value_bits, q.numerator.bit_length(), q.denominator.bit_length())
                checked += 1
                if (checked & 255) == 255:
                    clock.poll("integer spectral witness: positivity scan (%d values)" % checked)
        pair_entries = {}
        for sc, _ in M.factors:
            if len(sc) == 2:
                pair_entries[(min(sc), max(sc))] = cards[sc[0]] * cards[sc[1]]
        acc_entries = sum(pair_entries.values())
        max_block = max(pair_entries.values(), default=1)
        max_card = max((max(cards[i], cards[j]) for i, j in pair_entries), default=1)
        # |ln(x)| < max(bitlen(numerator), bitlen(denominator)); allow
        # endpoint rounding, four centering terms, cardinality scaling and
        # accumulation across every source occurrence. Charge integer objects
        # by a conservative CPython digit bound, not a fixed float size.
        integer_bits = (SW.GRID_BITS + (max_value_bits + 3).bit_length()
                        + max_block.bit_length() + (len(M.factors) + 1).bit_length() + 4)
        integer_bytes = 64 + 8 * ((integer_bits + 29) // 30)
        temp_bytes = (4096 + (160 + 4 * integer_bytes) * acc_entries
                      + (128 + 8 * integer_bytes) * (max_block + 2 * max_card))
        need = 2 * 8 * D * D + 8 * D + 40 * (2 * n + 1) + 4096
        admission = None
        if _adaptive:
            # At most one new log-cache entry per inspected occurrence. This
            # upper bound needs no second value scan or extra distinct set.
            # Existing cache charges, if any, already belong to entry live.
            cache_upper = ((checked + SW.CACHE_CHUNK - 1) // SW.CACHE_CHUNK
                           * SW.CACHE_CHUNK * SW.CACHE_ENTRY_BYTES)
            peak = max(metadata_bytes + need + temp_bytes + cache_upper,
                       need + _follow_on_bytes)
            admission = dict(available_bytes=available, metadata_bytes=metadata_bytes,
                             matrix_bytes=need, scratch_bytes=temp_bytes,
                             new_cache_upper_bytes=cache_upper,
                             follow_on_bytes=_follow_on_bytes,
                             integer_peak_upper_bytes=peak, integer_started=False,
                             source_values_scanned=checked,
                             scope='named ledger upper bound, not an RSS or runtime guarantee')
            if available is not None and peak > available:
                # These copied indexes are the only new containers so far.
                # Drop them before releasing the token and entering legacy.
                cards = off = pair_entries = None
                txn.release(meta)
                return legacy('legacy preselected: integer construction/proof peak does not fit', admission)
            admission['integer_started'] = True
        token = txn.reserve(need, "integer spectral witness: interval matrix and advisory fields")
        temporary = txn.reserve(temp_bytes, "integer spectral witness: exact pair accumulators and block workspace")
        A_lo = np.zeros((D, D))
        A_hi = np.zeros((D, D))
        h = np.zeros(D)
        acc = {}
        log_width = 0
        matrix_width_num, matrix_width_den = 0, 1
        nblocks = done = centered_entries = 0
        for i in range(n):
            for a in range(cards[i]):
                lo, hi = SW.log_enclosure(M.psi[i][a], cache)
                h[off[i] + a] += float((lo + hi) / 2)
                done += 1
                if (done & 63) == 63:
                    clock.poll("integer spectral witness: unary logs (%d)" % done)
        for fi, (sc, vals) in enumerate(M.factors):
            clock.poll("integer spectral witness: factor %d" % fi)
            if len(sc) == 1:
                i = sc[0]
                for a in range(cards[i]):
                    lo, hi = SW.log_enclosure(vals[a], cache)
                    h[off[i] + a] += float((lo + hi) / 2)
                continue
            i, j = sc
            ki, kj = cards[i], cards[j]
            lower, upper = [], []
            for value in vals:
                lo, hi = SW.log_enclosure(value, cache)
                l, u = _grid_integer(lo), _grid_integer(hi)
                lower.append(l)
                upper.append(u)
                log_width = max(log_width, u - l)
            rowlo = [sum(lower[a * kj:(a + 1) * kj]) for a in range(ki)]
            rowhi = [sum(upper[a * kj:(a + 1) * kj]) for a in range(ki)]
            collo = [sum(lower[a * kj + b] for a in range(ki)) for b in range(kj)]
            colhi = [sum(upper[a * kj + b] for a in range(ki)) for b in range(kj)]
            grandlo, grandhi = sum(rowlo), sum(rowhi)
            scale = ki * kj
            denominator = scale * GRID
            key = min(i, j), max(i, j)
            block = acc.get(key)
            if block is None:
                block = acc[key] = ([0] * scale, [0] * scale, denominator)
            assert block[2] == denominator
            flip = i != key[0]
            for a in range(ki):
                for b in range(kj):
                    at = a * kj + b
                    clo = scale * lower[at] - ki * rowhi[a] - kj * colhi[b] + grandlo
                    chi = scale * upper[at] - ki * rowlo[a] - kj * collo[b] + grandhi
                    width = chi - clo
                    if width * matrix_width_den > matrix_width_num * denominator:
                        matrix_width_num, matrix_width_den = width, denominator
                    dest = b * ki + a if flip else at
                    block[0][dest] += clo
                    block[1][dest] += chi
                if (a & 15) == 15:
                    clock.poll("integer spectral witness: block (%d, %d) row %d" % (i, j, a))
            # Identical exact midpoints and float addition order to the legacy
            # advisory fields. These fields do not become spectral proofs.
            for a in range(ki):
                h[off[i] + a] += float(F(rowlo[a] + rowhi[a], 2 * kj * GRID))
            for b in range(kj):
                h[off[j] + b] += float(F(collo[b] + colhi[b], 2 * ki * GRID))
            nblocks += 1
            centered_entries += scale
        converted = 0
        for (i, j), block in acc.items():
            for a in range(cards[i]):
                for b in range(cards[j]):
                    at = a * cards[j] + b
                    flo, fhi = SW.to_float_outward(F(block[0][at], block[2]), F(block[1][at], block[2]))
                    A_lo[off[i] + a, off[j] + b] = A_lo[off[j] + b, off[i] + a] = flo
                    A_hi[off[i] + a, off[j] + b] = A_hi[off[j] + b, off[i] + a] = fhi
                    converted += 1
                    if (converted & 255) == 255:
                        clock.poll("integer spectral witness: outward conversion (%d entries)" % converted)
        # Drop every retained alias of temporary pair/block storage before
        # releasing its token. None are exposed through the result record.
        acc = block = lower = upper = rowlo = rowhi = collo = colhi = None
        rec = dict(A_lo=A_lo, A_hi=A_hi, offsets=off, D=D, n=n, cards=cards,
                   pairs=len(pair_entries), blocks=nblocks,
                   log_width_max=float(F(log_width, GRID)),
                   matrix_width_max=float(F(matrix_width_num, matrix_width_den)),
                   h=h, bytes=need, token=token, seconds=CE.tnow() - t0,
                   cache=cache.record(), exact_accumulation=True,
                   construction=dict(method=METHOD, completed=True,
                                     selection_reason=('integer preflight admitted' if _adaptive else 'explicit integer constructor'),
                                     admission=admission,
                                     centered_entries=centered_entries,
                                     accumulated_integer_additions=2 * centered_entries,
                                     outward_entry_conversions=converted,
                                     temporary_bytes=temp_bytes,
                                     integer_bit_bound=integer_bits))
        clock.poll("integer spectral witness: complete")
        clo = chi = width = grandlo = grandhi = denominator = scale = l = u = 0
        matrix_width_num = matrix_width_den = log_width = 0
        txn.release(temporary)
        pair_entries = None
        txn.release(meta)
        if own_cache:
            cache.release()
        if own_txn:
            txn.release(token)
            rec["token"] = None
            txn.__exit__(None, None, None)
        return rec
    except BaseException as exc:
        # An exception traceback may retain this frame after ledger rollback.
        # Do not leave newly allocated tables/accumulators reachable through it.
        A_lo = A_hi = h = acc = block = lower = upper = None
        rowlo = rowhi = collo = colhi = pair_entries = cards = off = rec = None
        if own_cache:
            cache.release()
        if own_txn:
            txn.__exit__(type(exc), exc, exc.__traceback__)
        raise
