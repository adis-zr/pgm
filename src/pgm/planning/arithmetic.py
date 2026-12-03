"""Choose an admitted floating format from range and host properties."""
from dataclasses import dataclass
import numpy as np


@dataclass(frozen=True, slots=True)
class RationalArithmetic:
    name: str
    value: object
    exact: bool = True


def rational_arithmetic():
    """Select installed exact integer arithmetic with no floating conversion.

    Both representations admit the same prospective numerator/denominator
    bit growth. Fractions remain the independent reference implementation.
    """
    from gmpy2 import mpq
    return RationalArithmetic('gmpy2.mpq', mpq)


@dataclass(frozen=True, slots=True)
class RecoveryArithmetic:
    dtype: object
    range_bits: int
    itemsize: int
    wider: bool


def recovery_arithmetic(source_ranges, cards, order):
    # A conservative warning bound, not a certificate. Every actual product
    # still checks its operands before multiplication. No data or graph names.
    bound = 2 * sum(max(0, int(r)) for r in source_ranges)
    bound += sum(int(cards[v]).bit_length() + 2 for v in order)
    f = np.finfo(np.longdouble)
    available = min(-int(f.minexp), int(f.maxexp)) - 80
    if bound > 1000 and f.nmant >= 52 and available > 1000:
        return RecoveryArithmetic(np.longdouble, available, f.dtype.itemsize, True)
    return RecoveryArithmetic(np.float64, 1000, 8, False)
