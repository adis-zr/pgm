"""Fixed-work diagnostics. These do not replace cold end-to-end qualification."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time


def save(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def checkpoint_child(a):
    from fractions import Fraction as F
    from pgm.model.uai import load_bound
    from pgm.planning.problem import QueryProblem
    from pgm.runtime import progress
    packet = json.loads(a.packet.read_text())
    task, result = packet['task'], packet['result']
    bound = load_bound(Path(task['model']))
    deadline = time.monotonic() + 30
    problem = QueryProblem.from_bound(bound, queries=task['queries'], epsilon=F(task['epsilon']),
        request_delta=F(task['delta']), mode=task['mode'], seed=result['seed'],
        memory_bytes=3 << 30, deadline=deadline)
    calls = []
    original = progress.normalize_result
    def normalize(*args, **kw):
        wall, cpu = time.perf_counter(), time.process_time()
        try: return original(*args, **kw)
        finally: calls.append(dict(wall_s=time.perf_counter()-wall, cpu_s=time.process_time()-cpu))
    progress.normalize_result = normalize
    p = progress.WorkerProgress(a.out/'checkpoint', 'a'*32, time.monotonic(), deadline)
    p.bind(bound, problem, {}, {})
    wall, cpu = time.perf_counter(), time.process_time()
    checked = p.checkpoint(result)
    record = dict(calls=calls, wall_s=time.perf_counter()-wall, cpu_s=time.process_time()-cpu,
        published=checked['published'], sequence=p.sequence)
    assert checked['published'] == result['published'] and p.sequence == 1
    save(a.out/'RECORD.json', record)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('mode', choices=('imports', 'checkpoint', 'fixed', 'checkpoint-child'))
    p.add_argument('--out', type=Path, required=True); p.add_argument('--prior', type=Path)
    p.add_argument('--inventory', type=Path); p.add_argument('--packet', type=Path)
    p.add_argument('--arm', action='append', default=[]); p.add_argument('--repetitions', type=int, default=6)
    a = p.parse_args()
    if a.mode == 'checkpoint-child': return checkpoint_child(a)
    a.out.mkdir(parents=True, exist_ok=False)
    arms = [(name, Path(root)) for name, root in (s.split('=', 1) for s in a.arm)]
    frozen = dict(mode=a.mode, repetitions=a.repetitions, arms={name: dict(path=str(root),
        commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()) for name,root in arms})
    tasks = {}
    if a.mode != 'imports':
        cfg = json.loads((a.prior/'FREEZE.json').read_text())
        inv = {t['name']: t for t in json.loads(a.inventory.read_text())['tasks']}
        names = ('Promedus_14--all', 'Promedus_18--single', 'Promedus_18--all',
                 'Promedus_19--eight', 'Promedus_26--single')
        for name in names:
            i = next(i for i,t in enumerate(cfg['tasks']) if t['name'] == name)
            job = next(j for j in cfg['jobs'] if j['task'] == i and j['arm'] == 'CANDIDATE' and j['replicate'] == 2)
            result = json.loads((a.prior/'cells'/job['id']/'result.json').read_text())
            task = inv[name]
            for k in ('model','evidence'):
                assert hashlib.sha256(Path(task[k]).read_bytes()).hexdigest() == task[k+'_sha256']
            tasks[name] = dict(task=task, result=result)
            save(a.out/(name+'.json'), tasks[name])
        frozen['tasks'] = {k: hashlib.sha256((a.out/(k+'.json')).read_bytes()).hexdigest() for k in tasks}
    save(a.out/'FREEZE.json', frozen)
    records = []
    for rep in range(a.repetitions):
        for case in (['controller','worker'] if a.mode == 'imports' else tasks):
            for name, root in (arms if rep % 2 else list(reversed(arms))):
                folder = a.out/('%02d-%s-%s' % (rep, name, case)); folder.mkdir()
                env = dict(os.environ, PYTHONPATH=str(root/'src')+':'+str(root))
                env['PGM_NATIVE_CACHE'] = str(root.parent/('native-'+root.name))
                env.pop('PGM_RUNTIME_TRACE_DIR', None)
                env.pop('GBIDI_OWNER_DIR', None); env.pop('GBIDI_PARENT_JID', None)
                if a.mode == 'imports':
                    module = 'pgm.switchboard' if case == 'controller' else 'pgm.backends.worker'
                    code = ("import time; w=time.perf_counter(); c=time.process_time(); import " + module + "; "
                        "wall=time.perf_counter()-w; cpu=time.process_time()-c; import sys,json,resource; "
                        "u=resource.getrusage(resource.RUSAGE_SELF); print(json.dumps(dict(wall_s=wall,cpu_s=cpu,"
                        "entry_cpu_s=time.process_time(),modules=sorted(sys.modules),user_cpu_s=u.ru_utime,system_cpu_s=u.ru_stime)))")
                    cmd = [sys.executable, '-X', 'importtime', '-c', code]
                elif a.mode == 'checkpoint':
                    cmd = [sys.executable, __file__, 'checkpoint-child', '--packet', str(a.out/(case+'.json')), '--out', str(folder)]
                else:
                    packet = tasks[case]; task, result = packet['task'], packet['result']; attempt = result['attempts'][0]
                    assert ('signed_evidence' in attempt['configuration'] or 'native_exact' in attempt['configuration'])
                    choice = {k: attempt[k] for k in ('allowance_fraction','backend','configuration','planning_evidence','reason','structural_route')}
                    body = json.dumps(dict(schema='pgm.execution-plan/1', problem=attempt['expected_problem'],
                        policy='automatic', instruction=choice),sort_keys=True,separators=(',',':'),allow_nan=False)
                    fingerprint = hashlib.sha256(body.encode()).hexdigest()
                    assert fingerprint == attempt['execution_plan_fingerprint'], 'instructions changed'
                    plan = json.dumps(dict(body=body,fingerprint=fingerprint),sort_keys=True,separators=(',',':'))
                    deadline = time.monotonic()+8
                    worker = [sys.executable, '-m', 'pgm.backends.worker', '--backend',attempt['backend'],
                        '--structural-route',attempt['structural_route'],'--policy','automatic',
                        '--input',task['model'],'--output',str(folder/'result.json'),'--deadline',repr(deadline),
                        '--epsilon',task['epsilon'],'--delta',attempt['delta'],'--request-delta',task['delta'],
                        '--seed',str(result['seed']),'--memory-mib','3072','--mode',task['mode'],
                        '--configuration',json.dumps(attempt['configuration']),'--execution-plan',plan,
                        '--expected-binding',json.dumps(result['binding']),'--expected-problem',attempt['expected_problem'],
                        '--attempt-nonce','a'*32]
                    if task['queries'] is not None: worker += ['--queries', json.dumps(task['queries'])]
                    env['PGM_RUNTIME_TRACE_DIR'] = str(folder/'trace')
                    cmd = [sys.executable,'-m','pgm.supervision','--ledger',str(folder/'RECEIPTS.jsonl'),
                        '--scope','fixed-instructions','--job',folder.name,'--timeout','8','--interval','.005',
                        '--deadline-monotonic',repr(deadline),'--',*worker]
                    save(folder/'PLAN.json',dict(body=json.loads(body),fingerprint=fingerprint))
                save(folder/'LAUNCH.json',dict(command=cmd,source=frozen['arms'][name]))
                started = time.perf_counter()
                with (folder/'stderr.log').open('w') as error:
                    run = subprocess.run(cmd,cwd=root,env=env,text=True,stdout=subprocess.PIPE,stderr=error,timeout=12)
                record = dict(arm=name,case=case,rep=rep,outer_s=time.perf_counter()-started,returncode=run.returncode)
                (folder/'stdout.log').write_text(run.stdout)
                if run.returncode: raise RuntimeError(str(folder))
                if a.mode == 'imports': record.update(json.loads(run.stdout))
                elif a.mode == 'checkpoint': record.update(json.loads((folder/'RECORD.json').read_text()))
                else:
                    checked = json.loads((folder/'result.json').read_text())
                    fields = ('var','state','lo','hi','point','guarantee')
                    rows = lambda r: sorted([tuple(v[k] for k in fields) for v in r['answers'] if v['guarantee'] != 'NOT_PUBLISHED'])
                    assert rows(checked) == rows(result) and checked['outcome'] == 'COMPLETE'
                    assert checked['execution_plan_fingerprint'] == fingerprint
                    record.update(answers_equal=True,plan=fingerprint,worker_timings=checked['runtime_timings'],
                        worker_cpu_timings=checked['runtime_cpu_timings'],
                        work=checked['mechanism'].get('evidence_expansion',checked['mechanism'].get('stats')))
                records.append(record); save(a.out/'RECORDS.json',records)
                print(rep,name,case,round(record['outer_s'],4),flush=True)


if __name__ == '__main__': main()
