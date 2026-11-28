"""Common scheduling allowance for returning an already checked result.

This allowance is a scheduling heuristic, not a bound on operating-system
latency.  The worker and controller's final timestamp checks remain the
authorities for publication.
"""

PUBLICATION_RESERVE_SECONDS = 0.15


def publication_reserve(remaining: float) -> float:
    """Leave the existing fixed allowance, capped at a tenth of time left."""
    return min(PUBLICATION_RESERVE_SECONDS, max(0.0, remaining) / 10)
