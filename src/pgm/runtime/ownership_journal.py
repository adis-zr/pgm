"""Read only registrations that could belong to a newly created scope.

A supervisor captures this local bookmark BEFORE launching any owned child.
Every descendant registration is appended afterwards, including registrations
by older supervisor versions. The shared journal is retained for ancestors and
crash recovery. A bookmark is an optimization, never a completion certificate.
"""
import json
import os


def bookmark(path):
    try:
        with open(path, 'rb') as stream:
            info = os.fstat(stream.fileno())
            end = stream.seek(0, os.SEEK_END)
            stream.seek(max(0, end-64))
            anchor = stream.read(end-stream.tell())
            if end and not anchor.endswith(b'\n'):
                return None  # An interrupted/concurrent append: use the full journal.
            return dict(device=info.st_dev, inode=info.st_ino, offset=end, anchor=anchor.hex())
    except OSError:
        return None


def _offset(stream, cursor):
    if not isinstance(cursor, dict):
        return 0, False
    try:
        offset = cursor['offset']
        anchor = bytes.fromhex(cursor['anchor'])
        if (type(offset) is not int or offset < 0 or len(anchor) != min(offset, 64)
                or (offset and not anchor.endswith(b'\n'))): return 0, False
        info = os.fstat(stream.fileno())
        if (info.st_dev != cursor['device'] or info.st_ino != cursor['inode']
                or info.st_size < offset): return 0, False
        stream.seek(offset-len(anchor))
        if stream.read(len(anchor)) != anchor: return 0, False
        return offset, True
    except (KeyError, TypeError, ValueError, OSError):
        return 0, False


def read(path, cursor=None):
    """Return strict registration records and exact JSON bytes traversed.

    The cursor is local supervisor state, never taken from an editable START
    record. Recovery by another process continues to read the complete journal.
    Replacement, truncation or an invalid boundary falls back to a full scan.
    Validation also reads at most 64 boundary bytes, outside scanned_bytes.
    """
    with open(path, 'rb') as stream:
        offset, used = _offset(stream, cursor)
        stream.seek(offset)
        records = []
        for line in stream:
            record = json.loads(line.decode('utf-8'))
            if not isinstance(record, dict): raise ValueError('ownership registration must be an object')
            records.append(record)
        work = dict(cursor_used=used, skipped_prefix_bytes=offset,
                    scanned_bytes=stream.tell()-offset, registrations=len(records))
    return records, work
