"""Two sleep-only ownership checks, derived from FM41 payload."""
import json, os, sys, time
from pathlib import Path as P

job, _, out = map(P, sys.argv[1:])
j = json.loads(job.read_text())
assert 'pgm' not in sys.modules and j['arm']=='test'
if j['id']=='TEST-deadline':
    time.sleep(60)
    raise AssertionError('owner missed deadline')
elif j['id']=='TEST-cleanup':
    # Expose a registered, sleeping, separate-session child to the adopting owner.
    rd,wr=os.pipe()
    pid=os.fork()
    if pid==0:
        os.close(rd);os.setsid()
        with (out.parent/'registrations/groups.jsonl').open('a') as f:
            f.write(json.dumps(dict(pgid=os.getpgrp(),pid=os.getpid(),test=True))+'\n');f.flush();os.fsync(f.fileno())
        os.write(wr,b'1');os.close(wr);time.sleep(90);os._exit(8)
    os.close(wr);assert os.read(rd,1)==b'1';os.close(rd)
    result=dict(orphan=pid,expect_kill=True)
else:raise AssertionError(j)
assert 'pgm' not in sys.modules
with out.open('w') as f:
    json.dump(result,f,sort_keys=True);f.write('\n');f.flush();os.fsync(f.fileno())
print(j['id'],'OK')
