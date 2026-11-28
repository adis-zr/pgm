#!/usr/bin/env python3
"""Archive immutable experiment evidence with every member hash recorded."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import zipfile


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('workspace', type=Path)
    ap.add_argument('output', type=Path)
    args = ap.parse_args()
    root = args.workspace.resolve()
    if args.output.exists():
        raise SystemExit('Refusing to replace an evidence archive')
    selected = []
    prefixes = ('primary', 'primary2', 'primary-amended-analysis-1',
                'development', 'development2', 'boundary', 'dev-setup',
                'qualification', 'qualification-final', 'qualification2',
                'accounting', 'qual-cache', 'dev-cache', 'libdai/current_qualification')
    excluded_parts = {'__pycache__', '.pytest_cache', 'wheel_source', 'pip'}
    for prefix in prefixes:
        for folder, dirs, files in os.walk(root / prefix, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in excluded_parts)
            for name in sorted(files):
                p = Path(folder) / name
                if p.is_file() and not name.endswith('.pyc'):
                    selected.append(p)
    for p in (root / 'helpers').iterdir():
        if p.is_file() and not p.name.startswith('library_') and p.suffix in {'.json', '.jsonl', '.md', '.py', '.log'}:
            selected.append(p)
    for name in ('TOOLCHAIN.json', 'DOWNLOADS.json', 'MPFR_DEVELOPMENT.json', 'env.sh'):
        selected.append(root / 'toolchain' / name)
    for name in ('ENVIRONMENT.json',):
        if (root / name).is_file():
            selected.append(root / name)
    files = sorted(set(selected), key=lambda p: p.relative_to(root).as_posix())
    manifest = dict(schema='PGM_ROUND4_EVIDENCE_MEMBERS_1',
                    excluded='Disposable bytecode, pip download caches and wheel build-source copies. Logs, receipts, executed score artifacts, wheel probes and built wheels retained.',
                    accounting_scope='Snapshot before packet replay; final CHARGES and FINAL_ACCOUNTING sidecar reconcile later audit/restore receipts.',
                    members=[dict(path=p.relative_to(root).as_posix(), bytes=p.stat().st_size, sha256=digest(p)) for p in files])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p in files:
            z.write(p, 'evidence/' + p.relative_to(root).as_posix())
        z.writestr('evidence/EVIDENCE_MANIFEST.json', json.dumps(manifest, sort_keys=True, indent=2) + '\n')
    identity = dict(file=args.output.name, bytes=args.output.stat().st_size,
                    sha256=digest(args.output), members=len(files) + 1,
                    uncompressed_member_bytes=sum(x['bytes'] for x in manifest['members']))
    args.output.with_suffix('.identity.json').write_text(json.dumps(identity, indent=2) + '\n')
    print(json.dumps(identity))


if __name__ == '__main__':
    main()
