import hashlib
import json
from pathlib import Path

BASE = '4d2425d9392c93a936160cfe3da90c8ee5cc2543'
SRC = '0e9b14b20a73a39d7339fd42b29b19c2b32ed899'
TESTS = '173d51e8078dbbbc952845f51bf916037dec2b6c'

def save(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True)+'\n')

def read(path): return json.loads(Path(path).read_text())
def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()

