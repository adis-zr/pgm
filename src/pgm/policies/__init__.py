"""Internal scheduling policies, separate from the public guarantee contract.

Automatic is the sole production policy. Accepted and experimental remain
private reference strategies for comparisons and reproducibility. Backend
certification and publication are independent of policy selection.
"""
from __future__ import annotations

from . import accepted, experimental, automatic

POLICIES = {accepted.NAME: accepted, experimental.NAME: experimental, automatic.NAME: automatic}
DEFAULT_POLICY = automatic.NAME


def get(name: str):
    try:
        return POLICIES[name]
    except KeyError:
        raise ValueError("policy must be one of %s" % sorted(POLICIES)) from None


def names():
    return tuple(sorted(POLICIES))
