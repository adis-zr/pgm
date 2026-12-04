"""Full-process out-of-band ledger. No clocks, decisions or result mutation.

Count VM instructions with CPython monitoring and preserve C call boundaries as
opaque unless a separately identified kernel reports its internal counters.
This module is benchmark tooling, never imported by the normal library.
"""
import atexit
import dis
import hashlib
import json
import os
from pathlib import Path
import sys

TOOL_ID=4


def start(directory, source):
    import _pgm_work as native
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    pid=os.getpid(); prefix=directory/str(pid)
    meta=dict(schema='pgm.work-ledger/1',pid=pid,ppid=os.getppid(),argv=sys.orig_argv,
              source=source,python=sys.version,opcode_names=dis.opname,
              meter_binary_sha256=hashlib.sha256(Path(native.__file__).read_bytes()).hexdigest(),
              boundary='after sitecustomize observer bootstrap through atexit; bootstrap is a process-start unit',
              units='Python VM events; C calls are opaque boundaries; not machine or bit operations')
    Path(str(prefix)+'.start.json').write_text(json.dumps(meta)+'\n')
    mon=sys.monitoring;ev=mon.events
    mon.use_tool_id(TOOL_ID,'pgm-work-ledger')
    callbacks={ev.PY_START:native.start,ev.PY_RESUME:native.resume,ev.PY_THROW:native.resume,
               ev.PY_RETURN:native.returned,ev.PY_YIELD:native.finish,ev.PY_UNWIND:native.finish,
               ev.INSTRUCTION:native.instruction,ev.CALL:native.call}
    for event,cb in callbacks.items():mon.register_callback(TOOL_ID,event,cb)
    def finish():
        mon.set_events(TOOL_ID,0)
        data=dict(meta,**native.snapshot(),terminal=True)
        temp=Path(str(prefix)+'.tmp');temp.write_text(json.dumps(data,allow_nan=False)+'\n')
        temp.replace(Path(str(prefix)+'.json'))
        mon.free_tool_id(TOOL_ID)
    # Registered before the program's callbacks; reverse atexit ordering charges
    # its cleanup callbacks before stopping this ledger.
    atexit.register(finish)
    mon.set_events(TOOL_ID,sum(callbacks))

