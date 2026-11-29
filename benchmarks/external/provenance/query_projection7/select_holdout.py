"""Metadata-only selection of UAI holdout tasks. Does not import or invoke a solver."""
import collections,fractions,hashlib,json,pathlib,re,subprocess,zipfile
ROOT=pathlib.Path(__file__).resolve().parent
REPO=ROOT.parent/'repo'
TAG='PGM-QUERY-PROJECTION-ROUND7-HOLDOUT-v1'

def sha(b):return hashlib.sha256(b).hexdigest()
def write(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
def parse(raw):
 ts=iter(raw.decode().split());kind=next(ts);n=int(next(ts));cards=[int(next(ts)) for _ in range(n)]
 scopes=[tuple(int(next(ts)) for _ in range(int(next(ts)))) for _ in range(int(next(ts)))]
 h=hashlib.sha256();h.update(kind.encode());h.update(json.dumps(cards).encode());tot=0;maxn=0
 for scope in scopes:
  k=int(next(ts));tot+=k;maxn=max(maxn,k); vals=[str(fractions.Fraction(next(ts))) for _ in range(k)]
  h.update(json.dumps([list(scope),vals],separators=(',',':')).encode())
 assert next(ts,None) is None
 return {'variables':n,'factors':len(scopes),'domain_histogram':dict(sorted(collections.Counter(cards).items())),'max_arity':max(map(len,scopes)),'table_entries_total':tot,'table_entries_largest':maxn,'net_type':kind},h.hexdigest()

# Pin the source to existing public provenance and check bytes before parsing.
downloads=json.loads((REPO/'benchmarks/external/provenance/DOWNLOADS.json').read_text())
rows=[];archives={}
for item in downloads:
 p=ROOT/pathlib.Path(item['archive']).name;raw=p.read_bytes();assert sha(raw)==item['sha256'];z=zipfile.ZipFile(p);archives[p.name]=z
 for member in sorted(z.namelist()):
  if not member.endswith('.uai') or member+'.evid' not in z.namelist():continue
  name=pathlib.PurePosixPath(member).name[:-4];family='Protein' if re.fullmatch(r'\d\w{3}',name) else 'GridBN' if name.startswith('BN_') else re.sub(r'[_-]?\d.*$','',name)
  model=z.read(member);evid=z.read(member+'.evid');structure,canonical=parse(model)
  rows.append({'name':name,'family':family,'source_archive':p.name,'source_url':item['source_url'],'source_archive_sha256':item['sha256'],'source_member':member,'raw_model_sha256':sha(model),'raw_evidence_sha256':sha(evid),'canonical_model_sha256':canonical,'structure':structure})
# Use the earlier exhaustive DGP exposure scan, then scan all current tracked text
# for raw/canonical candidate hashes; exclude metadata-only source inventory files.
exposed={};historyfiles=[]
for name,key in [('INPUT_MANIFEST.json','tasks'),('EXPOSURE_HISTORY.json','tasks'),('HOLDOUT_FREEZE.json','tasks')]:
 p=REPO/'benchmarks/external'/name;x=json.loads(p.read_text());historyfiles.append({'path':str(p.relative_to(REPO)),'sha256':sha(p.read_bytes())})
 for r in x[key]:
  for k,v in r.items():
   if k in {'model_sha256','raw_model_sha256','canonical_model_sha256'} and isinstance(v,str):exposed.setdefault(v,[]).append(str(p.relative_to(REPO)))
p=REPO/'benchmarks/external/HOLDOUT_FREEZE.json';x=json.loads(p.read_text())
for r in x['exclusions']:
 exposed.setdefault(r['model_sha256'],[]).append('HOLDOUT_FREEZE.json: prior DGP exposure exclusion')
 for k,paths in r.get('matched_exposure_sources',{}).items():
  # Exact prior excluded raw model is sufficient; retain original sources.
  exposed[r['model_sha256']].extend(paths)
candidate_hashes={r[k] for r in rows for k in ('raw_model_sha256','canonical_model_sha256')}
scan=[]
paths=subprocess.check_output(['git','ls-files','-z'],cwd=REPO).decode().split('\0')
for rel in paths:
 p=REPO/rel
 if not rel or not p.is_file() or p.suffix.lower() not in {'.json','.jsonl','.md','.txt','.csv','.py','.sh'} or p.stat().st_size>50*1024*1024:continue
 if rel.startswith('benchmarks/external/provenance/') or rel=='benchmarks/external/HOLDOUT_FREEZE.json':continue
 raw=p.read_bytes();matches=set(re.findall(rb'(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])',raw));hits={h.decode() for h in matches}&candidate_hashes
 if hits:
  scan.append({'path':rel,'sha256':sha(raw),'matched_model_hashes':sorted(hits)})
  for h in hits:exposed.setdefault(h,[]).append(rel)
seen=set();eligible=[];excluded=[]
for r in rows:
 matches=sorted(set(sum([exposed.get(r[k],[]) for k in ('raw_model_sha256','canonical_model_sha256')],[])))
 if matches:r['excluded_by']=matches;excluded.append(r);continue
 key=(r['canonical_model_sha256'],r['raw_evidence_sha256'])
 if key in seen:r['excluded_by']=['duplicate canonical model/evidence'];excluded.append(r);continue
 seen.add(key);eligible.append(r)
byfam=collections.defaultdict(list)
for r in eligible:byfam[r['family']].append(r)
selected=[]
for family,group in sorted(byfam.items()):
 group.sort(key=lambda r:(r['structure']['table_entries_total'],r['canonical_model_sha256'],r['raw_model_sha256']))
 for i,r in enumerate(group):
  r['size_half']=min(1,2*i//len(group));r['selection_rank']=sha((TAG+'\n'+r['raw_model_sha256']+'\n'+r['raw_evidence_sha256']).encode())
 for half in range(2):
  members=[r for r in group if r['size_half']==half]
  if members:selected.append(min(members,key=lambda r:r['selection_rank']).copy())
# Materialize immutable original bytes; no model/evidence conversion.
inputs=ROOT/'inputs'/'round7';inputs.mkdir(parents=True,exist_ok=True)
tasks=[]
for r in selected:
 z=archives[r['source_archive']];model=z.read(r['source_member']);evid=z.read(r['source_member']+'.evid');filename=r['raw_model_sha256'][:16]+'.uai';p=inputs/filename;p.write_bytes(model);pathlib.Path(str(p)+'.evid').write_bytes(evid)
 r.update({'model':'inputs/round7/'+filename,'evidence':'inputs/round7/'+filename+'.evid','model_sha256':r['raw_model_sha256'],'evidence_sha256':r['raw_evidence_sha256'],'split':'held_out_model','exposure_status':'not_found_in_available_prior_records','task_identity':sha((r['raw_model_sha256']+'\n'+r['raw_evidence_sha256']).encode())})
 tasks.append(r)
manifest={'schema':'PGM_QUERY_ROUND7_HELDOUT_MODELS_V1','selection':{'tag':TAG,'rule':'Exclude all current61 models and prior DGP exposure exclusions; additionally exclude any model hash appearing in current tracked non-provenance text. Within each remaining family sort by (raw table-entry count, canonical model hash, raw model hash), split into lower/upper halves by floor(2*i/n), choose minimum SHA256(tag newline raw_model_sha256 newline raw_evidence_sha256) per half. No solver execution or outcome inspection.','source_models':len(rows),'excluded_models':len(excluded),'eligible_models':len(eligible),'eligible_families':{f:len(g) for f,g in sorted(byfam.items())},'selected_count':len(tasks),'claim':'New held-out task identities within known benchmark families; no unseen-family or absolute never-before-used claim. Available history is incomplete.','metadata_only':True,'no_solver_executed':True,'implementation_blinding':'Selection agent only; names/results withheld from implementation agents until source freeze.'},'downloads':downloads,'exposure_history_bindings':historyfiles,'additional_exposure_scan':scan,'tasks':tasks}
write(ROOT/'ROUND7_HELDOUT_MODELS.json',manifest)
write(ROOT/'CANDIDATE_INVENTORY.json',{'source_models':rows,'eligible_models':eligible,'excluded_models':excluded})
print(json.dumps({'sources':len(rows),'excluded':len(excluded),'eligible':len(eligible),'families':manifest['selection']['eligible_families'],'selected_count':len(tasks),'selection_sha256':sha((ROOT/'ROUND7_HELDOUT_MODELS.json').read_bytes())},indent=2))
print([(r['name'],r['family'],r['structure']['variables'],r['structure']['table_entries_total']) for r in tasks])
