"""Verify a separately pinned FM42 manifest and safely restore every member."""
from pathlib import Path
from hashlib import sha256
import json, sys, tarfile

manifest, target = map(Path, sys.argv[1:3])
if not __debug__ or sha256(manifest.read_bytes()).hexdigest()!=sys.argv[3]:
    raise ValueError('manifest pin')
m=json.loads(manifest.read_text())
archive=manifest.parent/'PGM_FM42_COMPLETE_EVIDENCE.tar.xz'


def verify(data, row):
    assert len(data)==row['bytes'] and sha256(data).hexdigest()==row['sha256']


assert m['archive']['name']==archive.name
verify(archive.read_bytes(),m['archive'])
members={x['path']:x for x in m['members']}
assert len(members)==len(m['members'])==m['member_count']
target.mkdir(parents=True,exist_ok=False)
with tarfile.open(archive,'r:xz') as f:
    for item in f:
        p=Path(item.name)
        assert item.isfile() and p.parts[0]=='fm42' and '..' not in p.parts and str(p)==item.name
        row=members.pop(item.name)
        assert item.size==row['bytes']
        data=f.extractfile(item).read()
        verify(data,row)
        out=target/p
        out.parent.mkdir(parents=True,exist_ok=True)
        with out.open('xb') as dest:
            dest.write(data)
assert not members
for row in m['files']:
    verify((target/'fm42/delivery'/row['name']).read_bytes(),row)
print('Verified',m['member_count'],'members and',len(m['files']),'embedded deliverables.')
