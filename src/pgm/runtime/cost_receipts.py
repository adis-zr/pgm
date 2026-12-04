"""Bounded phase receipts, never deadline, planning or certificate authorities.

No files, callbacks, per-token instrumentation or monotonic deadline reads.
OS counters may be unavailable; that cannot refuse an inference request.
User/system CPU is OS accounting, not an explanation of a particular syscall.
"""
from __future__ import annotations

import gc
import sys
import time

try:
    from resource import getrusage, RUSAGE_SELF
except ImportError:  # The public API also works without Unix resource counters.
    getrusage = None
    RUSAGE_SELF = None

_USAGE = dict(user_s='ru_utime', system_s='ru_stime', minor_faults='ru_minflt',
              major_faults='ru_majflt', voluntary_switches='ru_nvcsw',
              involuntary_switches='ru_nivcsw', input_blocks='ru_inblock', output_blocks='ru_oublock')


def sample():
    result = dict(wall_s=time.perf_counter(), cpu_s=time.process_time())
    usage = None
    if getrusage is not None:
        try:
            usage = getrusage(RUSAGE_SELF)
        except (OSError, ValueError):
            pass
    result.update({k: getattr(usage, v, None) for k, v in _USAGE.items()})
    result['live_blocks'] = sys.getallocatedblocks() if hasattr(sys, 'getallocatedblocks') else None
    for i, generation in enumerate(gc.get_stats()[:3]):
        result['gc%d_collections' % i] = generation['collections']
    return result


def difference(before, after):
    return {k: (after[k] - value if value is not None and after.get(k) is not None else None)
            for k, value in before.items()}


def record():
    return dict(schema='pgm.phase-resources/1', entry=sample(), stages={})


def finish(receipt, name, before):
    """Accumulate repeated phase spans; live_blocks is a signed delta, not peak RSS."""
    delta = difference(before, sample())
    previous = receipt['stages'].get(name)
    if previous is None:
        receipt['stages'][name] = dict(calls=1, **delta)
    else:
        previous['calls'] += 1
        for key, value in delta.items():
            previous[key] = (previous[key] + value
                             if previous.get(key) is not None and value is not None else None)


class Sequence:
    """One fixed sequence of adjacent phases, including an unfinished phase on refusal."""
    def __init__(self, phase):
        self.record = record()
        self.record['active_phase'] = phase
        self.previous = self.record['entry']

    def advance(self, next_phase, work=None):
        now = sample()
        phase = self.record['active_phase']
        self.record['stages'][phase] = dict(difference(self.previous, now), work=work)
        self.record['active_phase'] = next_phase
        self.previous = now
