from pathlib import Path
import subprocess, json, hashlib, zipfile, os, sys

R = Path('/workspace/scratch/226d1e4428b0')
candidate = R / 'pgm-performance-round3'
baseline = R / 'pgm-layout-migration'
root = R / 'performance_round3_restore'
root.mkdir(exist_ok=False)
code = root / 'code'
bundle = root / 'records.bundle'
base = 'a862f8e25ce214f5dbbe66b457e15a349c9004c1'
scored = '23a1136bb9cdeca205e7444e58a4aedbb66f6a65'
head = '2581cf7d5f48b8f049aa712002360607bfc1841e'
def run(args, cwd=None):
    p = subprocess.run(args, cwd=cwd, text=True, capture_output=True)
    print('$', ' '.join(map(str,args)), flush=True)
    print(p.stdout, end='', flush=True)
    print(p.stderr, end='', flush=True)
    p.check_returncode()
    return p.stdout.strip()
assert run(['git','rev-parse','HEAD'],candidate) == head
assert not run(['git','status','--porcelain'],candidate)
changed = run(['git','diff','--name-only',scored,head],candidate).splitlines()
assert changed and all(p.startswith('documentation/performance/round3/') for p in changed)
run(['git','bundle','create',str(bundle),'performance/cost-reduction','^'+base],candidate)
run(['git','init',str(code)])
run(['git','fetch','--no-tags',str(baseline),base],code)
run(['git','checkout','--detach',base],code)
before = subprocess.run(['git','cat-file','-e',head+'^{commit}'],cwd=code,capture_output=True)
assert before.returncode != 0, 'Restore already contains candidate before importing bundle'
run(['git','bundle','verify',str(bundle)],code)
run(['git','fetch',str(bundle),'refs/heads/performance/cost-reduction:refs/heads/review/performance-round3'],code)
run(['git','checkout','--detach',head],code)
assert run(['git','rev-parse','HEAD'],code) == head
archive = code / 'documentation/performance/round3/archive/PRIMARY_RUN.zip'
identity = json.loads((archive.parent/'IDENTITY.json').read_text())
digest = hashlib.sha256(archive.read_bytes()).hexdigest()
assert digest == 'cfd8aaa5cd5ba669b5a964e7a66cca720ff4ede5291abfc6752fafb79137349b'
raw = root / 'raw'
raw.mkdir()
with zipfile.ZipFile(archive) as z:
    for member in z.infolist():
        assert (raw/member.filename).resolve().is_relative_to(raw.resolve())
    z.extractall(raw)
freezes = list(raw.rglob('FREEZE.json'))
assert len(freezes) == 1, freezes
run_dir = freezes[0].parent
output = root/'replay'
env = dict(os.environ, PYTHONPATH=str(code/'src'))
p = subprocess.run([sys.executable,str(code/'benchmarks/external/replay_performance3.py'),
    '--code-checkout',str(code),'--run-dir',str(run_dir),'--output-dir',str(output)],
    cwd=root,env=env,text=True,capture_output=True)
(root/'replay_stdout.log').write_text(p.stdout)
(root/'replay_stderr.log').write_text(p.stderr)
print(p.stdout, flush=True)
receipt = json.loads((output/'REPLAY_RECEIPT.json').read_text())
assert p.returncode == 1 and receipt['replay_ok'] is True, (p.returncode,receipt)
assert receipt['recorded_cells']==732 and receipt['relocated_input_files']==122
assert receipt['relocated_reference_files']==3
assert receipt['original_campaign_validity']=='PASS'
assert receipt['original_campaign_completeness']=='PASS'
assert receipt['original_campaign_release']=='HOLD'
assert not run(['git','status','--porcelain'],code)
result = dict(restore_ok=True,base_commit=base,scored_commit=scored,restored_commit=head,
    candidate_absent_before_bundle_import=True,source_changes_after_scoring=0,
    source_diff_paths=changed,bundle_sha256=hashlib.sha256(bundle.read_bytes()).hexdigest(),
    raw_archive_sha256=digest,replay_exit_code=p.returncode,replay_ok=receipt['replay_ok'],
    release='HOLD',scope='Bundle restore and archived analysis replay; no inference rerun')
(root/'RESTORE_TEST.json').write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps({k:v for k,v in result.items() if k!='source_diff_paths'}),flush=True)
