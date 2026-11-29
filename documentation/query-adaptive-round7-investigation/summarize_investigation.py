from pathlib import Path
from fractions import Fraction as F
import json,collections,statistics,hashlib
root=Path(__file__).resolve().parent
r=json.loads((root/'timed/ANALYSIS.json').read_text());cells=json.loads((root/'timed/CELLS.json').read_text())
groups=collections.defaultdict(list)
for c in cells: groups[(c['task'],c['block'],c['seed'])].append(c)
conflicts=[];compared=0
for key,rows in groups.items():
 for i,a in enumerate(rows):
  for b in rows[i+1:]:
   for q in set(a.get('published_rows',{}))&set(b.get('published_rows',{})):
    x,y=a['published_rows'][q],b['published_rows'][q];compared+=1
    if max(F(x['lo']),F(y['lo']))>min(F(x['hi']),F(y['hi'])):conflicts.append(dict(group=key,arms=[a['arm'],b['arm']],coordinate=q))
coverage={}
for cohort in ['loss_models','sentinel','query_guard']:
 coverage[cohort]={}
 for comparison in ['B_vs_A','C_vs_A','C_vs_B']:
  rows=[p for p in r['pairs'] if p['cohort']==cohort and p['comparison']==comparison]
  coverage[cohort][comparison]=dict(pairs=len(rows),pairs_with_coordinate_losses=sum(bool(p['lost_coordinates']) for p in rows),lost_coordinate_instances=sum(len(p['lost_coordinates']) for p in rows),lost_complete_variable_instances=sum(len(p['lost_complete_variables']) for p in rows))
counts={m:{a:[c['published'] for c in sorted(cells,key=lambda c:c['block']) if c['task']==m and c['arm']==a] for a in 'ABC'} for m in ['1jer','1qt9','BN_13','ObjectDetection_24']}
checks={}
for directory,freeze_name in [('fixed','FIXED_FREEZE.json'),('crossover','FREEZE.json')]:
 config=json.loads((root/directory/freeze_name).read_text());digest=config['frozen_identity_sha256'];n=0
 for folder in (root/directory/'runs').iterdir():
  for boundary in ['before','after']:
   record=json.loads((folder/f'identity_{boundary}.json').read_text());identity=record.get('identity',record)
   actual=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(',',':')).encode()).hexdigest()
   assert actual==digest,(directory,folder,boundary)
   n+=1
 checks[directory]=dict(boundaries=n,all_equal_frozen_identity=True)
summary=dict(analysis_kind='post-outcome descriptive supplement; no gate changes',timed_cells=len(cells),coverage=coverage,coordinate_counts=counts,interval_pairs_compared=compared,disjoint_pairs=conflicts,independent_boundary_recheck=checks,
 query_guards=[{k:p[k] for k in ['task','seed','baseline_complete','candidate_complete']} for p in r['pairs'] if p['cohort']=='query_guard'],
 conditional_phase='NOT_RELEASED: no justified production repair',historical_integration_status='HOLD_UNCHANGED')
(root/'SUMMARY.json').write_text(json.dumps(summary,sort_keys=True,indent=2)+'\n')
print(json.dumps(summary,sort_keys=True,indent=2))
