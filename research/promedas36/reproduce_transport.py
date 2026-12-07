"""Small transport-only reproducer, no inference and no production changes.

Run with the public campaign's Python on the same host. The failing FM36
public request itself is retained at runs/A096-ALL, with original input/query
bytes, original binding, public result and owned receipt. No numerical rerun
is needed to establish that no worker started.
"""
import json,os,subprocess,sys
from pathlib import Path
root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent
query=json.loads((root/'inputs/A096.ALL.json').read_text())
payload=json.dumps(query,separators=(',',':'))
print(json.dumps({'coordinates':len(query),'payload_bytes_including_NUL':len(payload.encode())+1,'SC_ARG_MAX':os.sysconf('SC_ARG_MAX')}))
try:
 subprocess.run([sys.executable,'-c','pass',payload],check=True,timeout=2)
except OSError as e:
 print(json.dumps({'errno':e.errno,'reason':str(e),'no_inference_launched':True}))
 assert e.errno==7
else:
 raise SystemExit('Host did not reproduce the recorded per-argument limit')
