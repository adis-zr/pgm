"""Freeze one query per held-out real model using metadata and a hash only."""
import hashlib,json,pathlib
ROOT=pathlib.Path(__file__).resolve().parent
TAG='query-adaptive7-query-v1'
p=ROOT/'ROUND7_HELDOUT_MODELS.json';model_manifest_bytes=p.read_bytes();x=json.loads(model_manifest_bytes)
tasks=[]
for original in x['tasks']:
 r=dict(original)
 tokens=iter((ROOT/r['model']).read_text().split());kind=next(tokens);n=int(next(tokens));cards=[int(next(tokens)) for _ in range(n)]
 et=list(map(int,(ROOT/r['evidence']).read_text().split()));assert len(et)==1+2*et[0];ev=dict(zip(et[1::2],et[2::2]));assert len(ev)==et[0];assert all(0<=v<n and 0<=a<cards[v] for v,a in ev.items())
 eligible=[v for v in range(n) if v not in ev];assert eligible
 def rank(v):return hashlib.sha256((r['model_sha256']+'\n'+TAG+'\n'+str(v)).encode()).hexdigest()
 v=min(eligible,key=rank);query=[[v,a] for a in range(cards[v])]
 r.update({'query_variable':v,'query':query,'query_sha256':hashlib.sha256(json.dumps(query,separators=(',',':')).encode()).hexdigest(),'query_selection_rank':rank(v),'query_profile':'single8','contract':{'outer_wall_seconds':8.0,'epsilon':'1/200','delta':'1e-6','mode':'auto','internal_allowance_policy':'unchanged existing single8 policy'},'query_selection_tag':TAG})
 tasks.append(r)
x['schema']='PGM_QUERY_PROJECTION7_EVAL_V1';x['model_selection_manifest_sha256']=hashlib.sha256(model_manifest_bytes).hexdigest();x['query_selection']={'tag':TAG,'rule':"Choose minimum SHA256(model_sha256 + '\\n' + tag + '\\n' + decimal variable id) among unobserved original variables; request every state of that variable.",'profiles':['single8'],'solver_outcomes_consulted':False,'numeric_truth_consulted':False,'task_count':len(tasks),'arms':4,'repeats':2,'cell_count':len(tasks)*4*2};x['tasks']=tasks
out=ROOT/'QUERY_PROJECTION7_EVAL.json';out.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
print(json.dumps({'manifest_sha256':hashlib.sha256(out.read_bytes()).hexdigest(),'selected_model_count':len(tasks),'query_coordinate_counts':sorted(len(r['query']) for r in tasks),'total_coordinates':sum(len(r['query']) for r in tasks),'input_bytes':sum((ROOT/r[k]).stat().st_size for r in tasks for k in ('model','evidence')),'solver_runs':0},indent=2))
