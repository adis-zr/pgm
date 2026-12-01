"""Legacy stream arithmetic counts and an unfitted scheduling projection.

Counts are exact add/mul totals for the legacy update path and arithmetic-only
upper bounds when static leaf invariance omits tree updates. Input preparation,
invariance recognition, bookkeeping, allocation, branches and clock checks are
excluded. Recognition still runs under the execution deadline. These are not
whole-work or runtime bounds, nor inference certificates. The ratio rescales
the existing policy's units without changing its rate or admission.
"""
from __future__ import annotations


def arithmetic_counts(m, n, selected_a=None, selected_b=None):
    """Count legacy add/mul calls for one complete component enumeration.

    Adaptive arithmetic plus actual omitted tree multiplies equals this count
    on the same completed component/mask. Recognition is additional excluded
    work, so this relation does not bound total work or elapsed time.
    """
    if type(m) is not int or type(n) is not int or m < 0 or n < 0 or m > 62:
        raise ValueError("invalid admitted stream dimensions")
    def mask(values, size):
        if values is None:
            return tuple(range(size))
        values = tuple(values)
        if any(type(v) is not int or not 0 <= v < size for v in values) or len(set(values)) != len(values):
            raise ValueError("invalid stream query mask")
        return values
    aa, bb = mask(selected_a, m), mask(selected_b, n)
    configurations = 1 << m
    pa = 1 << (max(1, m) - 1).bit_length()
    pb = 1 << m.bit_length()
    tree = pa - 1 + 2*n*(pb - 1) + (configurations - 1)*((pa.bit_length() - 1) + 2*n*(pb.bit_length() - 1))
    full = tree + configurations*(6*n + 1) + (m*configurations//2 if m else 0)
    # The complete-mask reference retains the original all-numerator path,
    # including its last suffix multiplication, in both update implementations.
    complete = len(aa) == m and len(bb) == n
    suffix = n if complete else (n - 1 - min(bb) if bb else 0)
    retained = tree + configurations*(2*n + 1 + 3*len(bb) + suffix) + (len(aa)*configurations//2 if m else 0)
    units = configurations*(m+n)
    return dict(full_arithmetic=full, retained_arithmetic=retained,
                full_scheduling_units=units,
                projected_scheduling_units=(units*retained + full - 1)//full,
                requested_a=len(aa), requested_b=len(bb), configurations=configurations,
                full_component=complete,
                arithmetic_scope="exact legacy add/mul count; arithmetic-only upper bound for adaptive leaf updates",
                excluded_work="input preparation, invariance recognition, bookkeeping, allocation, branches and clock checks; not a whole-work or time bound")
