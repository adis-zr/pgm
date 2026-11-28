"""Opt-in diagnostic worker observer; never imported by the installed package."""
import os
import sys

def is_worker(argv):
    # A supervisor command also contains its child's argv after '--'. Only
    # the module invoked by THIS interpreter may activate the observer.
    return argv[1:3] == ['-m', 'pgm.backends.worker']

if os.environ.get('PGM_BN13_TRACE') and is_worker(sys.orig_argv):
    from pathlib import Path
    from observer import install
    install(Path(os.environ['PGM_BN13_TRACE']))
    if os.environ.get('PGM_BN13_ENGINE_RESERVE'):
        from reserve_observer import install as reserve_install
        reserve_install(Path(os.environ['PGM_BN13_TRACE']), float(os.environ['PGM_BN13_ENGINE_RESERVE']))
