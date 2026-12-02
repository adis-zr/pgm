"""Compatibility import for the shared recovery planner."""
import sys
from pgm.planning import recovery_work as _shared
sys.modules[__name__] = _shared
