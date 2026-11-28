"""Relocated, read-only reproduction of BN_13 diagnostic analysis. No inference."""
from pathlib import Path
import argparse, hashlib, json, os, runpy, sys

def digest(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True)
    p.add_argument('--code',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();root=a.root.resolve();code=a.code.resolve();out=a.output.resolve()
    f=json.loads((root/'runs/FREEZE.json').read_text())
    oldroot=Path(f['roots']['baseline']).parent
    assert not root.is_relative_to(oldroot) and not code.is_relative_to(oldroot)
    assert not out.is_relative_to(root) and not out.is_relative_to(code)
    out.mkdir(exist_ok=False)
    protected={str(x):digest(x) for x in root.rglob('*') if x.is_file()}
    blocked=[]
    def guard(event,args):
        if event=='open' and args and isinstance(args[0],(str,bytes,os.PathLike)):
            path=Path(os.fsdecode(args[0])).resolve()
            if path.is_relative_to(oldroot):
                blocked.append(str(path));raise PermissionError('Original diagnostic workspace unavailable')
    sys.addaudithook(guard)
    here=code/'benchmarks/diagnostics/bn13'
    for script,sub in [('analyze_checkpoints.py','checkpoints'),('analyze_reserve.py','reserve')]:
        sys.argv=[str(here/script),'--root',str(root),'--code',str(code),'--output',str(out/sub)]
        try:runpy.run_path(str(here/script),run_name='__main__')
        except SystemExit as e:assert e.code in (None,0), (script,e.code)
    comparisons={}
    for original,replayed,ignored in [
        (root/'analysis/CHECKPOINT_ANALYSIS.json',out/'checkpoints/CHECKPOINT_ANALYSIS.json',{'input_hashes','source_file'}),
        (root/'reserve_analysis/RESERVE_ANALYSIS.json',out/'reserve/RESERVE_ANALYSIS.json',{'input_hashes','script_sha256'})]:
        before=json.loads(original.read_text());after=json.loads(replayed.read_text())
        b={k:v for k,v in before.items() if k not in ignored};c={k:v for k,v in after.items() if k not in ignored}
        assert b==c, 'Reproduced analysis differs: '+original.name
        assert sorted(before['input_hashes'].values())==sorted(after['input_hashes'].values())
        comparisons[original.name]=dict(all_nonpath_results_identical=True,ignored_metadata=sorted(ignored),input_content_hashes_identical=True)
    assert (root/'analysis/CHECKPOINT_CURVES.json').read_bytes()==(out/'checkpoints/CHECKPOINT_CURVES.json').read_bytes()
    assert not blocked and all(digest(path)==h for path,h in protected.items())
    receipt=dict(replay_ok=True,inference_executed=False,original_root_blocked=str(oldroot),blocked_read_attempts=blocked,
        comparisons=comparisons,curves_byte_identical=True,evidence_files_unchanged=len(protected),
        code_root=str(code),input_root=str(root),historical_release='HOLD')
    (out/'REPLAY_RECEIPT.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt))

if __name__=='__main__':main()
