"""Recompute derived evidence after a standalone archive extraction; no inference."""
from pathlib import Path
import hashlib,json,subprocess,sys,tarfile

root=Path(sys.argv[1]).resolve();repo=Path(sys.argv[2]).resolve()
destination=root/'review-extract';destination.mkdir()
with tarfile.open(root/'PGM_FM36R_COMPLETE_EVIDENCE.tar.xz') as t:t.extractall(destination,filter='data')
fresh=destination/'fm36r';original=fresh/'original';original.mkdir()
with tarfile.open(fresh/'ORIGINAL_COMPLETE_EVIDENCE.tar.xz') as t:t.extractall(original,filter='data')
with (destination/'audit.log').open('w') as f:
    subprocess.run([sys.executable,str(repo/'research/promedas36r/analyze.py'),str(fresh)],check=True,stdout=f,stderr=f)
checks={}
for name in ['SUMMARY.json','ROWS.json','CHECKS.json','ATTEMPTS.json','CONTROL_PARITY.json','TRANSPORT.json','COMBINED.json','QUERY_SAVINGS.json','RESULTS.csv','COMPARISONS.csv']:
    original_bytes=(root/'analysis'/name).read_bytes();recomputed=(fresh/'analysis'/name).read_bytes()
    assert original_bytes==recomputed,name
    checks[name]=hashlib.sha256(recomputed).hexdigest()
manifest_path=root/'PGM_FM36R_MANIFEST.json';manifest=json.loads(manifest_path.read_text())
manifest['verification']['standalone_archive_analysis_recomputed_identically']=checks
manifest_path.write_text(json.dumps(manifest,indent=2,sort_keys=True)+'\n')
print(json.dumps(dict(standalone_analysis_identical=True,derived_files=len(checks))))
