"""One cold isolated call, run by dense.py with the selected venv and -I."""
import importlib.util
import json
from pathlib import Path
import sys

import pgm


def main():
    model, query, checkout = map(Path, sys.argv[1:])
    path = Path(pgm.__file__).resolve()
    isolated = (sys.flags.isolated and not path.is_relative_to(checkout)
                and importlib.util.find_spec('research') is None)
    Path('isolation.json').write_text(json.dumps(dict(
        isolated=bool(isolated), pgm=str(path), executable=sys.executable,
        sys_path=sys.path, cwd=str(Path.cwd()))))
    if not isolated:
        raise RuntimeError('expected clean installed package with no research path')
    req = json.loads(query.read_bytes())
    sites = req['sites']
    coordinates = None if sites == 'all' else [(s, a) for s in sites for a in range(4)]
    request = pgm.InferenceRequest(model, budget=19.5, memory_mib=3072, mode='auto',
                                   epsilon=req['epsilon'], delta=req['delta'], seed=1,
                                   queries=coordinates)
    answer = pgm.infer(request=request).to_dict()
    if any(k.split('.')[0] == 'research' for k in sys.modules):
        raise RuntimeError('research imported during call')
    Path('answer.json').write_text(json.dumps(answer, default=str, allow_nan=False) + '\n')


if __name__ == '__main__':
    main()
