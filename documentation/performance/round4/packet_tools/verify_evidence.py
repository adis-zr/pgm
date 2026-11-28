#!/usr/bin/env python3
"""Verify the complete extracted evidence inventory and both executed closures."""
import argparse
import hashlib
import json
from pathlib import Path


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('evidence', type=Path)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    root = args.evidence.resolve()
    manifest = json.loads((root / 'EVIDENCE_MANIFEST.json').read_text())
    expected = {item['path']: item for item in manifest['members']}
    assert len(expected) == len(manifest['members']), 'duplicate member'
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    assert actual == set(expected) | {'EVIDENCE_MANIFEST.json'}, 'inventory mismatch'
    for relative, item in expected.items():
        path = (root / relative).resolve()
        assert path.is_relative_to(root), relative
        assert path.stat().st_size == item['bytes'], relative
        assert digest(path) == item['sha256'], relative
    artifacts = {}
    for name in ('primary', 'primary2'):
        run = root / name
        freeze = json.loads((run / 'FREEZE.json').read_text())
        for item in freeze['archived_artifacts'].values():
            path = (run / item['path']).resolve()
            assert path.is_relative_to(run), path
            assert digest(path) == item['sha256'], path
        artifacts[name] = dict(references=len(freeze['archived_artifacts']),
                               distinct_files=len({x['path'] for x in freeze['archived_artifacts'].values()}))
    result = dict(all_ok=True, verified_members=len(expected),
                  manifest_sha256=digest(root / 'EVIDENCE_MANIFEST.json'), artifacts=artifacts)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps(result))


if __name__ == '__main__':
    main()
