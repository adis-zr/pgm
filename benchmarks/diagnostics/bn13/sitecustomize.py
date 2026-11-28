"""Opt-in diagnostic worker observer; never imported by the installed package."""
import os
import sys

if os.environ.get('PGM_BN13_TRACE') and 'pgm.backends.worker' in sys.orig_argv:
    from pathlib import Path
    from observer import install
    install(Path(os.environ['PGM_BN13_TRACE']))
