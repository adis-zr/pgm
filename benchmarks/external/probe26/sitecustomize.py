"""Explicit child-process diagnostic only; never installed in the environment."""
import os

if os.environ.get('PGM_COST_TRACE_DIR'):
    import cost_probe
    cost_probe.install()
