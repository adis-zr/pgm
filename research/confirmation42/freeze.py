"""Produce the two prospective records. No engine import or numerical work."""
import hashlib, json, os, platform, resource, subprocess, sys, time
from pathlib import Path as P

here = P(__file__).resolve().parent
repo = here.parents[1]
root = repo.parent / 'fm42'
doc = repo / 'documentation/confirmation42'
prev = here.parent / 'difficulty41'
fixtures = repo / 'documentation/difficulty41/fixtures'
sys.path.insert(0, str(prev))
from check import sha, load, checked_ref

BASE = 'd11753f26af0c22e56f00485202b63407bc83dc7'
CASE = 'B22-P3-K8'
REF = 'accepted/runs/REF-B22-P3-K8/result.json'
REFHASH = 'fa82135ec57438c26358fb7b7547367a083419ea0c6bbdadcdc152e49fbaa282'
PINS = {
    '.uai': '34c508bf08b240822755f1982b44d6b909452b94ca976c33a895937a8745aff0',
    '.uai.evid': '9a271f2a916b0b6ee6cecb2426f0b3206ef074578be55d9bc94f6f3fe3ab86aa',
    '-ALL.json': '1445b4831d80fbd6d47d72b08c68d71c4e80b449e011eb0eab37abc8931d9f1a',
    '-FOCUSED.json': 'de8501d7469c57ba8473187c353dc7f21c3f9c925066019b38b02d4c136c7e9b'}
PROBE = 'c0b21dd30296599ee7d880c810ffa1a857634e177594ab8bb1817e7fef33b6c2'


def git(*args):
    return subprocess.check_output(['git', *args], text=True, cwd=repo).strip()


def record(p, x):
    with p.open('x') as f:
        json.dump(x, f, sort_keys=True, indent=2)
        f.write('\n')
        f.flush()
        os.fsync(f.fileno())


def files(base):
    return {str(p.relative_to(base)): sha(p) for p in sorted(base.rglob('*')) if p.is_file()}


def host():
    cpu = dict(l.split(':', 1) for l in P('/proc/cpuinfo').read_text().split('\n\n')[0].splitlines() if ':' in l)
    return dict(platform=platform.platform(), machine=platform.machine(),
                boot_hash=sha(P('/proc/sys/kernel/random/boot_id')), kernel=platform.release(),
                cpu={k.strip(): v.strip() for k, v in cpu.items() if k.strip() in
                     ['vendor_id', 'model name', 'model', 'stepping', 'microcode', 'cpu family']},
                affinity=sorted(os.sched_getaffinity(0)), memory=P('/proc/meminfo').read_text().splitlines()[0],
                limits={k: list(resource.getrlimit(getattr(resource, k))) for k in dir(resource) if k.startswith('RLIMIT_')})


def inventory():
    assert sha(doc/'CONTRACT.txt') == '553ebf94e1f4dc3959234d9c77dcf66575366e8999161f44a6bcfa04b737f131'
    assert sha(prev/'probe.py') == PROBE
    assert sha(root/REF) == REFHASH
    for k, v in PINS.items():
        assert sha(fixtures/(CASE+k)) == sha(root/'accepted'/(CASE+k)) == v
    schedules = [(1, 'ALL', 'CSA'), (1, 'FOCUSED', 'CSA'), (2, 'FOCUSED', 'SAC'),
                 (2, 'ALL', 'SAC'), (3, 'ALL', 'ACS'), (3, 'FOCUSED', 'ACS')]
    old = load(fixtures.parent/'INVENTORY.json')['evaluation']
    jobs = []
    for rep, scope, sequence in schedules:
        request = CASE+'-'+scope
        targets = range(44) if scope == 'ALL' else [0, 11, 22, 33]
        qs = [[x, s] for x in targets for s in range(2)]
        assert load(fixtures/(request+'.json')) == qs
        for pos, label in enumerate(sequence, 1):
            route = dict(A='auto', S='stream', C='support')[label]
            template, = [x for x in old if x['id'] == 'R1-'+request+'-'+route]
            slot = len(jobs)+1
            j = dict(template, id=f'FM42-{slot:02d}-R{rep}-{scope}-{label}', slot=slot,
                     repetition=rep, position=pos, label=label)
            assert j['arm'] == ('primary' if label == 'A' else 'forced') and j.get('force', 'auto') == route
            assert j['model'] == CASE+'.uai' and j['query'] == request+'.json' and j['requested'] == len(qs)
            assert j['query_sha256'] == PINS['-'+scope+'.json']
            assert j['binding'] == dict(model_sha256=PINS['.uai'], evidence_sha256=PINS['.uai.evid'])
            assert [j[k] for k in ('seed','memory_mib','mode','delta','epsilon','inner','outer')] == [
                4001, 3072, 'deterministic', '0', '1/200', 20, 22]
            jobs.append(j)
    checked_ref(jobs[0], load(root/REF))
    assert len(jobs) == 18 and sum(x['requested'] for x in jobs) == 864
    tests = [dict(id='TEST-cleanup', arm='test', outer=5, internal_limit=4),
             dict(id='TEST-deadline', arm='test', outer=5, internal_limit=.60)]
    return dict(start_monotonic=1200, deadline_monotonic=6600, debit_cap=432, jobs_cap=20,
                fixtures={CASE+k:v for k,v in PINS.items()}, reference=REF, reference_sha256=REFHASH,
                reference_terminal_sha256=sha((root/REF).parent/'terminal.json'), tests=tests, evaluation=jobs)


def freeze(which):
    assert __debug__ and time.monotonic() < 6600
    manifest = root/'provenance/PGM_FM41_MANIFEST.json'
    assert sha(manifest) == '7a7e08f8c2a92f7370a37eae5864bac59627ea1a8043a72420c4633ad8f9b839'
    base = load(manifest)['commits']['delivery']
    assert git('rev-parse', BASE, BASE+'^{tree}', BASE+':src', BASE+':tests').split() == [
        base[x] for x in ('commit','root','src','tests')]
    assert base['commit'] == BASE
    inv = inventory()
    if which == 'A':
        assert git('rev-parse','HEAD') == BASE and not (root/'ledger.jsonl').exists()
        record(doc/'INVENTORY.json', inv)
        record(root/'setup/host.json', host())
    assert load(doc/'INVENTORY.json') == inv and load(root/'setup/host.json') == host()
    assert files(repo.parent/'venv/lib/python3.12/site-packages') == load(root/'setup/site_files.json')
    common = dict(base=base, inventory=sha(doc/'INVENTORY.json'), contract=sha(doc/'CONTRACT.txt'),
                  protocol=sha(doc/'PROTOCOL.md'), setups=files(root/'setup'),
                  harness=files(here), inherited=files(prev), manifest41=sha(manifest),
                  order=[j['id'] for j in inv['evaluation']])
    extra = {}
    if which == 'B':
        assert not git('status','--porcelain') and git('rev-parse','HEAD^') == BASE
        a = load(doc/'FREEZE_A.json')
        assert all(a[k] == v for k,v in common.items())
        lines = [json.loads(x) for x in (root/'ledger.jsonl').read_text().splitlines()]
        assert [x['kind'] for x in lines] == ['RESERVE','SPAWNED','TERMINAL','CLOSE']*2
        for j, t, c in zip(inv['tests'], lines[2::4], lines[3::4], strict=True):
            f = root/'runs'/j['id']/'terminal.json'
            assert t == dict(kind='TERMINAL', **load(f)) and t['id'] == c['id'] == j['id']
            assert t['closed'] and not t['stop'] and t['status']=='COMPLETED'
            assert c['covered'] and c['outer_ok'] and sha(f)==c['terminal_sha256']
        extra = dict(freeze_a=git('rev-parse','HEAD'), freeze_a_tree=git('rev-parse','HEAD^{tree}'),
                     prefix=[x['id'] for x in lines[3::4]], prefix_ledger=sha(root/'ledger.jsonl'),
                     prefix_files=files(root/'runs'), amendments=[])
    record(doc/f'FREEZE_{which}.json', dict(**common, **extra, at_monotonic=time.monotonic()))


if __name__ == '__main__':
    assert sys.argv[1] in ('A','B')
    freeze(sys.argv[1])
