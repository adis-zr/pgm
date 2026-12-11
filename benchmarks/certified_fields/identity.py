"""Prelaunch identity for two installations and their native build records."""
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys

BASE = "65fb22985d6adbca9393b437beb84330742b20db"
REPO = Path(__file__).resolve().parents[2]


def git(*args):
    return subprocess.check_output(["git", *args], cwd=REPO, text=True).strip()


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def describe(commit, folder):
    wheel, = folder.glob("*.whl")
    return dict(commit=commit, root=git("rev-parse", commit+"^{tree}"),
                src=git("rev-parse", commit+":src"), tests=git("rev-parse", commit+":tests"),
                pgm=git("rev-parse", commit+":src/pgm"), wheel=wheel.name,
                wheel_sha256=sha(wheel), native_record_sha256=sha(folder/"native.json"),
                native=json.loads((folder/"native.json").read_bytes()), deps_sha256=sha(folder/"deps"))


if __name__ == "__main__":
    out = Path(sys.argv[1]).resolve()
    if git("status", "--porcelain") or git("merge-base", BASE, "HEAD") != BASE:
        raise SystemExit("Expected clean integration tree descending from reviewed main")
    data = dict(frozen=datetime.now(timezone.utc).isoformat(), platform=platform.platform(),
                machine=platform.machine(), branch=git("branch", "--show-current"),
                base=describe(BASE, out/"build/base"),
                candidate=describe(git("rev-parse", "HEAD"), out/"build/cand"),
                cli_diagnostic="once after dense runs, LC1s75 site 57, same budget, independent replay",
                comparison="no forced policy, one scored call per dense setting and arm",
                preservation_requests=sha(out/"preservation_inputs/requests.json"))
    with (out/"identity.json").open("x") as f:
        json.dump(data, f, indent=2, sort_keys=True)
        f.write("\n")
    print(sha(out/"identity.json"))
