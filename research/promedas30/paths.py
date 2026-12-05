"""Relocate immutable receipts without rewriting their original identities."""
from pathlib import Path


class Paths:
    def __init__(self, old=None, new=None):
        if bool(old) != bool(new):
            raise ValueError('both relocation roots are required')
        self.old = Path(old) if old else None
        self.new = Path(new) if new else None

    def __call__(self, path):
        p = Path(path)
        if self.old:
            p = self.new / p.relative_to(self.old)
        return p


def arguments(parser):
    parser.add_argument('--relocate-from', type=Path)
    parser.add_argument('--relocate-to', type=Path)
