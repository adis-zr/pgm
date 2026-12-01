"""Round12 archive authentication, including the separately pinned held source."""
from __future__ import annotations
import hashlib
from pathlib import Path
import subprocess
if __package__:
    from . import analyze_query_performance9 as inherited
else:
    import analyze_query_performance9 as inherited
runner = inherited.runner
h = inherited.h
_safe_relative = inherited._safe_relative

def source_objects(frozen, issues, repo=None):
    """Authenticate every source root from Git blobs, including the detached harness."""
    repo = Path(repo or runner.REPO).resolve()
    records = {}
    if set(frozen.get('roots', {})) != {'baseline', 'held', 'candidate', 'harness'}:
        issues.append('Expected baseline, held, candidate and harness source roots')
    for key, root in sorted(frozen.get('roots', {}).items()):
        before = len(issues)
        commit, sources = root.get('commit'), root.get('sources')
        checked = 0
        if not isinstance(commit, str) or len(commit) != 40 or any(c not in '0123456789abcdef' for c in commit):
            issues.append('Invalid frozen source commit:' + key)
            records[key] = dict(status='FAIL', checked_files=0)
            continue
        if not isinstance(sources, dict) or not sources:
            issues.append('Missing frozen source closure:' + key)
            records[key] = dict(status='FAIL', checked_files=0)
            continue
        paths = []
        for relative, digest in sorted(sources.items()):
            if not _safe_relative(relative) or not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
                issues.append('Invalid frozen source binding:' + key + ':' + str(relative))
            else:
                paths.append(relative)
        try:
            request = ''.join(commit + ':' + relative + '\n' for relative in paths).encode()
            process = subprocess.run(['git', '-C', str(repo), 'cat-file', '--batch'], input=request, capture_output=True, timeout=90)
            if process.returncode:
                raise ValueError('Git object read failed')
            data, offset = process.stdout, 0
            for relative in paths:
                end = data.find(b'\n', offset)
                if end < 0:
                    raise ValueError('Truncated Git header')
                header, offset = data[offset:end], end + 1
                if header.endswith(b' missing'):
                    issues.append('Frozen source object missing:' + key + ':' + relative)
                    continue
                fields = header.split()
                if len(fields) != 3 or fields[1] != b'blob':
                    raise ValueError('Expected Git blob')
                size = int(fields[2])
                if size < 0 or data[offset + size:offset + size + 1] != b'\n':
                    raise ValueError('Truncated Git blob')
                digest = hashlib.sha256(data[offset:offset + size]).hexdigest()
                offset += size + 1
                checked += 1
                if digest != sources[relative]:
                    issues.append('Frozen source object differs:' + key + ':' + relative)
            if offset != len(data):
                raise ValueError('Unexpected Git trailing bytes')
        except (OSError, ValueError, subprocess.TimeoutExpired) as error:
            issues.append('Source object verification failed:' + key + ':' + type(error).__name__)
        records[key] = dict(status='CHECKED' if len(issues) == before and checked == len(sources) else 'FAIL', commit=commit, source_files=len(sources), checked_files=checked)
    return dict(status='CHECKED' if set(records) == {'baseline', 'held', 'candidate', 'harness'} and all(r['status'] == 'CHECKED' for r in records.values()) else 'FAIL', roots=records,
                scope='SHA256 of frozen Git blobs; no original checkout path is read.')


def archived_identity(root, frozen, issues):
    root = Path(root).resolve()
    archives = frozen.get('archived_artifacts') or {}
    required = {frozen['libdai_binary']: frozen['libdai_sha256'], frozen['libdai_qualification_path']: frozen['libdai_qualification_sha256']}
    for record in frozen['roots'].values():
        for original, digest in record.get('natives', {}).items():
            if original in required and required[original] != digest:
                issues.append('Conflicting executed artifact identity:' + original)
            required[original] = digest
    for original in sorted(set(required) - set(archives)):
        issues.append('Executed artifact absent from packet:' + original)
    checked = []
    for original, record in sorted(archives.items()):
        relative = record.get('path')
        if not _safe_relative(relative):
            issues.append('Unsafe archived artifact:' + original)
            continue
        path = (root / relative).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            issues.append('Missing/escaping archived artifact:' + original)
            continue
        digest = h.sha(path)
        if digest != record.get('sha256') or original in required and digest != required[original]:
            issues.append('Archived artifact hash differs:' + original)
        checked.append(dict(path=relative, sha256=digest))
    for name, digest in sorted(frozen.get('input_manifests', {}).items()):
        path = runner.HERE / name
        if Path(name).name != name or not path.is_file() or h.sha(path) != digest:
            issues.append('Input manifest differs:' + name)
    objects = source_objects(frozen, issues)
    return dict(required_artifacts=len(required), archived_artifacts=len(archives), verified_packet_files=checked, source_objects=objects)

