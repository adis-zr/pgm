"""Owned, bounded transport of explicit queries; no inference or selection."""
import json
import os
from pathlib import Path
import stat
import time

import psutil


class QueryTransportRefused(Exception):
    def __init__(self, kind, reason):
        super().__init__(reason)
        self.kind, self.reason = kind, reason


def poll(deadline):
    if time.monotonic() >= deadline:
        raise QueryTransportRefused('DEADLINE', 'explicit-query transport deadline')


def payload_limit(memory_bytes):
    # Reserve for the bytes, JSON tree, integer/tuple copies and duplicate set.
    # The complete owned-tree RSS cap remains the physical guard. This local
    # admission is against current headroom, never a new request allowance.
    remaining = memory_bytes - psutil.Process().memory_info().rss - 4096
    return max(0, remaining // 128)


def write_queries(path, queries, *, deadline, memory_bytes):
    """Stream compact ASCII JSON into this attempt's private directory."""
    poll(deadline)
    limit = payload_limit(memory_bytes)
    size = 0
    created = False
    try:
        with Path(path).open('xb') as stream:
            created = True
            for chunk in json.JSONEncoder(separators=(',', ':')).iterencode(queries):
                poll(deadline)
                data = chunk.encode('ascii')
                size += len(data)
                if size > limit:
                    raise QueryTransportRefused('MEMORY', 'explicit-query transport exceeds admitted headroom')
                stream.write(data)
        poll(deadline)
    except BaseException:
        if created:
            Path(path).unlink(missing_ok=True)
        raise
    return dict(schema='pgm.query-transport/1', kind='owned-file', bytes=size,
                coordinates=len(queries), payload_limit_bytes=limit)


def read_queries(path, *, deadline, memory_bytes):
    """Read a stable regular file without following a symlink or waiting on a FIFO.

    Return text, so JSON null cannot acquire the meaning of an omitted request.
    Coordinate/domain validation and query-problem binding remain in the worker.
    """
    poll(deadline)
    if not hasattr(os, 'O_NONBLOCK') or not hasattr(os, 'O_NOFOLLOW'):
        raise QueryTransportRefused('INVALID_TASK', 'safe explicit-query file admission unavailable')
    limit = payload_limit(memory_bytes)
    try:
        fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | getattr(os, 'O_CLOEXEC', 0))
        try:
            before = os.fstat(fd)
            if not stat.S_ISREG(before.st_mode):
                raise QueryTransportRefused('INVALID_TASK', 'query payload must be a regular file')
            if before.st_size > limit:
                raise QueryTransportRefused('MEMORY', 'query payload exceeds admitted headroom')
            chunks = []
            remaining = before.st_size + 1
            while remaining:
                poll(deadline)
                part = os.read(fd, min(65536, remaining))
                if not part:
                    break
                chunks.append(part)
                remaining -= len(part)
            after = os.fstat(fd)
        finally:
            os.close(fd)
        payload = b''.join(chunks)
        identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns)
        if len(payload) != before.st_size or identity(before) != identity(after):
            raise QueryTransportRefused('INVALID_TASK', 'query payload changed during transport')
        poll(deadline)
        return payload.decode('ascii')
    except (OSError, UnicodeError) as error:
        raise QueryTransportRefused('INVALID_TASK', 'unreadable explicit-query payload: '+str(error)[:160]) from error
