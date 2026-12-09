"""Verify the external manifest and extract regular files into a new fm41 directory."""
from pathlib import Path
from hashlib import sha256
import json
import sys
import tarfile

manifest = Path(sys.argv[1])
target = Path(sys.argv[2])
expected = sys.argv[3]
assert __debug__ and sha256(manifest.read_bytes()).hexdigest() == expected
m = json.loads(manifest.read_text())
archive = manifest.parent / m['archive']['name']
assert archive.stat().st_size == m['archive']['bytes']
assert sha256(archive.read_bytes()).hexdigest() == m['archive']['sha256']
members = {k['path']: k for k in m['members']}
assert len(members) == m['member_count'] == len(m['members'])
target.mkdir(parents=True, exist_ok=True)
assert not (target / 'fm41').exists()
with tarfile.open(archive, 'r:xz') as source:
    for item in source:
        f = Path(item.name)
        assert item.isfile() and f.parts[0] == 'fm41' and '..' not in f.parts
        entry = members.pop(item.name)
        data = source.extractfile(item).read()
        assert len(data) == entry['bytes'] and sha256(data).hexdigest() == entry['sha256']
        dst = target / f
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open('xb') as out:
            out.write(data)
assert not members
for record in m['files']:
    f = target / 'fm41/delivery' / record['name']
    assert f.stat().st_size == record['bytes'] and sha256(f.read_bytes()).hexdigest() == record['sha256']
print('Verified', m['member_count'], 'archive members and', len(m['files']), 'standalone files')
