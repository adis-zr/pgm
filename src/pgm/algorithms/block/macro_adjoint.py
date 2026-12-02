"""Compatibility import for the common macro-recovery planner."""
import sys
from pgm.planning import macro_adjoint as _shared
sys.modules[__name__] = _shared
