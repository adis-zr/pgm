"""Verify the one external FM36 manifest and every archive member, without extraction."""
import hashlib
import json
from pathlib import Path
import sys
import tarfile


def digest_stream(f):
    h = hashlib.sha256()
    while chunk := f.read(1 << 20):
        h.update(chunk)
    return h.hexdigest()


def verify(manifest, archive):
    manifest = json.loads(Path(manifest).read_text())
    archive = Path(archive)
    with archive.open('rb') as f:
        assert digest_stream(f) == manifest['archive']['sha256'], 'archive digest'
    assert archive.stat().st_size == manifest['archive']['bytes'], 'archive size'
    expected = {r['path']: r for r in manifest['members']}
    assert len(expected) == len(manifest['members']), 'duplicate manifest member'
    seen = set()
    with tarfile.open(archive, 'r:xz') as tar:
        for member in tar:
            assert member.isfile(), 'only regular evidence files permitted'
            assert member.name in expected and member.name not in seen, member.name
            assert member.size == expected[member.name]['bytes'], member.name
            with tar.extractfile(member) as f:
                assert digest_stream(f) == expected[member.name]['sha256'], member.name
            seen.add(member.name)
    assert seen == set(expected), 'missing member'
    print(json.dumps({'verified_members': len(seen), 'archive_sha256': manifest['archive']['sha256'],
                      'delivery_commit': manifest['repository']['delivery_commit']}))


if __name__ == '__main__':
    verify(*sys.argv[1:])
