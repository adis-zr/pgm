"""Complete native setup before freezing *all* cache paths, including aliases.

Invoke after pgm.build with the installed candidate interpreter and its cache.
The verified structural loaders create hash-named copies at first load.
Only the copies of already compiled programs may be added in this step.
"""
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from pgm.algorithms.structural import cex_executor, stream_float


def files(path):
    return {str(p.relative_to(path)): sha256(p.read_bytes()).hexdigest()
            for p in path.rglob("*") if p.is_file()}


def main():
    start = time.monotonic()
    root = Path(os.environ["PGM_NATIVE_CACHE"]).resolve()
    before = files(root)
    for builder, loader in ((cex_executor.build, cex_executor.load),
                            (stream_float.build, stream_float._load_verified)):
        record = builder()
        if record["binary_sha256"] not in before.values():
            raise RuntimeError("build the identical installation with pgm.build before staging loaders")
        loader(record)
    after = files(root)
    if not before.items() <= after.items():
        raise RuntimeError("native file changed during loader setup")
    additions = {}
    for name in after.keys() - before.keys():
        aliases = [p for p, digest in before.items() if digest == after[name]]
        if not aliases or after[name] not in name:
            raise RuntimeError("unexpected cache insertion")
        additions[name] = aliases
    print(json.dumps(dict(before=before, after=after, aliases=additions,
                          preparation_s=time.monotonic()-start), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
