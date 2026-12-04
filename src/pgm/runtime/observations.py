"""Optional process observations, separate from deadline and certificate clocks.

Set PGM_RUNTIME_TRACE_DIR for one JSONL sidecar per process. These records have
no authority: absent, incomplete or malformed traces cannot authorize an answer
or extend an allowance. A failed observation must not change inference behavior.
perf_counter timestamps are observational; no extra monotonic deadline reads.
"""
from __future__ import annotations

import os
import time

DIRECTORY = os.environ.get('PGM_RUNTIME_TRACE_DIR')
_gc = dict(collections=0, wall_s=0., cpu_s=0.)
_gc_start = None


def _collection(phase, info):
    global _gc_start
    if phase == 'start':
        _gc_start = (time.perf_counter(), time.process_time())
    elif _gc_start is not None:
        _gc['collections'] += 1
        _gc['wall_s'] += time.perf_counter() - _gc_start[0]
        _gc['cpu_s'] += time.process_time() - _gc_start[1]
        _gc_start = None


def snapshot():
    result = dict(perf_counter_s=time.perf_counter(), process_cpu_s=time.process_time())
    try:
        import resource
        for label, who in [('self', resource.RUSAGE_SELF), ('children', resource.RUSAGE_CHILDREN)]:
            usage = resource.getrusage(who)
            result[label] = {k: getattr(usage, k) for k in
                ('ru_utime', 'ru_stime', 'ru_minflt', 'ru_majflt', 'ru_inblock',
                 'ru_oublock', 'ru_nvcsw', 'ru_nivcsw')}
    except (ImportError, OSError, ValueError):
        result['self'] = result['children'] = None
    try:
        with open('/proc/self/schedstat') as stream:
            fields = [int(s) for s in stream.read().split()]
        result['scheduler'] = dict(run_ns=fields[0], wait_ns=fields[1], timeslices=fields[2])
    except (OSError, ValueError, IndexError):
        result['scheduler'] = None
    result['gc'] = dict(_gc)
    return result


def emit(event, **fields):
    if not DIRECTORY:
        return
    try:
        import json
        record = dict(schema='pgm.runtime-observation/1', pid=os.getpid(),
                      event=event, **snapshot(), fields=fields)
        os.makedirs(DIRECTORY, exist_ok=True)
        # One writer per PID; each line is independently readable after a kill.
        with open(os.path.join(DIRECTORY, '%d.jsonl' % os.getpid()), 'a') as stream:
            stream.write(json.dumps(record, allow_nan=False) + '\n')
    except (OSError, ValueError, TypeError):
        pass


if DIRECTORY:
    import atexit
    import gc
    gc.callbacks.append(_collection)
    atexit.register(emit, 'process.atexit')
    emit('process.observer_ready', perf_counter_clock=time.get_clock_info('perf_counter').implementation,
         monotonic_clock=time.get_clock_info('monotonic').implementation)
