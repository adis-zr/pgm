"""Own one unchanged qualified libDAI call and validate its output within 120s."""
import hashlib,json,subprocess,sys,time
from pathlib import Path
from fractions import Fraction as F
start=time.monotonic();task,folder,binary,algorithm=sys.argv[1:];t=json.loads(Path(task).read_text());out=Path(folder)
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
binding={'model_sha256':sha(t['model']),'evidence_sha256':sha(t['model']+'.evid')};assert binding==t['binding']
query=out/'queries.txt';query.write_text(str(len(t['queries']))+'\n'+'\n'.join(f'{v} {s}' for v,s in t['queries'])+'\n')
cmd=[binary,t['model'],t['model']+'.evid',str(out/'answers.txt'),str(out/'side.json'),algorithm,str(query)]
try:
 p=subprocess.run(cmd,timeout=max(.001,119.9-(time.monotonic()-start)))
 outcome='REFUSED';answers=[]
 if p.returncode==0:
  tok=(out/'answers.txt').read_text().split();assert tok[:2]==['QUERY',str(len(t['queries']))] and len(tok)==2+3*len(t['queries'])
  for k,q in enumerate(t['queries']):
   v,s,x=tok[2+3*k:5+3*k];assert [int(v),int(s)]==q and 0<=F(x)<=1
   answers.append(dict(variable=int(v),state=int(s),point=x,guarantee='NONE'))
  assert binding=={'model_sha256':sha(t['model']),'evidence_sha256':sha(t['model']+'.evid')}
  outcome='COMPLETE' if time.monotonic()-start<=120 else 'LATE'
 r=dict(outcome=outcome,answers=answers,published=len(answers),binding=binding,wall_s=time.monotonic()-start,
        side=json.loads((out/'side.json').read_text()) if (out/'side.json').exists() else {},returncode=p.returncode)
except subprocess.TimeoutExpired:
 r=dict(outcome='TIMEOUT',answers=[],published=0,binding=binding,wall_s=time.monotonic()-start,reason='whole comparator 120-second window')
(out/'result.json').write_text(json.dumps(r,sort_keys=True,indent=2)+'\n')
