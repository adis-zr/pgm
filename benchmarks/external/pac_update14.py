#!/usr/bin/env python3
"""Frozen, fixed-prefix PAC update diagnostic; never selects production policy."""
from __future__ import annotations
import time
PROCESS_STARTED = time.monotonic()
import argparse
from collections import Counter, defaultdict
import hashlib
import importlib.metadata
import json
import math
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

if __package__:
    from . import query_adaptive14 as base
else:
    import query_adaptive14 as base

REPO = Path(__file__).resolve().parents[2]
SELF = 'benchmarks/external/pac_update14.py'
NOTE = 'documentation/query-adaptive14/PAC_UPDATE_PROTOCOL.md'
MOMENTS = ('SA', 'SXXf', 'SXXff', 'A', 'B', 'Lam', 'Psi', 'P', 'Q', 'Qabs', 'R')
COUNTERS = ('coordinate_updates', 'coordinate_updates_skipped', 'full_width_reduction_entries',
            'matrix_elementwise_entries', 'matrix_elementwise_entries_skipped')
ENV_KEYS = ('PYTHONPATH', 'PYTHONHASHSEED', 'OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS',
            'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS')
sha, write = base.sha, base.atomic_json


def protocol():
    return dict(schema='PGM_PAC_UPDATE_PLAN_14', kernels=['masked', 'vectorized'], replicates=[1, 2, 3],
        batch=1024, measured_updates=32, warm_updates=1, expected_cells=84, outer_seconds=5,
        cleanup_reserve_s=2, memory_mib=3072, ceiling_s=600, schedule='targeted', alpha_total=1e-6,
        epsilon=0.005, epsilon_numeric=1e-12, seed_tag='pgm-pac-update14-fixed-prefix-v1',
        generator='NumPy Generator(PCG64(seed)); each prefix draws X then C-contiguous f with random(float64); '
                  'X[::17]=0, X[1::19]=2**-900, X[2::23]=1; f[::31]=0, f[1::37]=1',
        comparison='Independent full-width pre-retirement recurrence; binary64 live/global identity at every complete prefix; frozen stopped histories.',
        timing='Sum of 32 update_batch call walls; generation, independent recurrence, hashes and observation excluded there but included in child receipt wall.',
        performance_claim=False, production_dispatch_changed=False)


def jobs():
    cases = [dict(K=k, live=k*n//4, layout=layout) for k in (16, 64, 256)
             for n in (1, 3) for layout in ('prefix', 'interleaved')]
    cases += [dict(K=64, live=n, layout='prefix') for n in (0, 64)]
    cases.sort(key=lambda c: base.inherited.digest(['pac-update14-order', c]))
    result = []
    for repeat in (1, 2, 3):
        for index, case in enumerate(cases):
            name = f"k{case['K']}_live{case['live']}_{case['layout']}"
            seed = int(base.inherited.digest([protocol()['seed_tag'], case, repeat])[:16], 16)
            arms = ['masked', 'vectorized']
            if (index + repeat) % 2: arms.reverse()
            for position, kernel in enumerate(arms):
                result.append(dict(case, case=name, kernel=kernel, replicate=repeat, seed=seed,
                    job=f'{name}__{kernel}__r{repeat}', pair_id=f'{name}__r{repeat}',
                    pair_position=position, schedule_index=len(result)))
    return result


def live_indices(job):
    k, count = job['K'], job['live']
    if job['layout'] == 'prefix': return list(range(count))
    if job['layout'] != 'interleaved' or count not in (k//4, 3*k//4): raise ValueError('Unknown live layout')
    return [j for j in range(k) if (j % 4 == 0 if count == k//4 else j % 4 != 3)]


def expected_counters(job):
    p = protocol(); b, steps, k, live = p['batch'], p['measured_updates'], job['K'], job['live']
    actual = live if job['kernel'] == 'masked' or not live else k
    return dict(coordinate_updates=steps*b*live, coordinate_updates_skipped=steps*b*(k-live),
        full_width_reduction_entries=steps*6*b*k if live else 0,
        matrix_elementwise_entries=steps*7*b*actual,
        matrix_elementwise_entries_skipped=steps*7*b*(k-actual))


def manifest(root):
    result = base.source_manifest(root)
    for relative in (SELF, NOTE): result[relative] = sha(Path(root) / relative)
    return dict(sorted(result.items()))


def runtime_identity():
    distribution = importlib.metadata.distribution('numpy'); artifacts = {}
    for relative in distribution.files or []:
        if '.so' in Path(str(relative)).name or str(relative).endswith('numpy/__init__.py'):
            path = Path(distribution.locate_file(relative)).resolve()
            if path.is_file(): artifacts[str(path)] = sha(path)
    if not artifacts: raise ValueError('Missing NumPy artifact inventory')
    return dict(python=str(Path(sys.executable).absolute()), python_sha256=sha(Path(sys.executable).resolve()),
                python_version=sys.version, byteorder=sys.byteorder, numpy_version=distribution.version, numpy_artifacts=artifacts)


def identity(config):
    if config['protocol'] != protocol(): raise ValueError('Protocol changed')
    for key, record in config['roots'].items():
        base.common.clean_tree(record['path'])
        if base.git(record['path'], 'rev-parse', 'HEAD') != record['commit'] or manifest(record['path']) != record['sources']:
            raise ValueError('Source identity changed: ' + key)
    if runtime_identity() != config['runtime']: raise ValueError('Runtime artifacts changed')


def archived_sources(config, issues):
    result = {}
    for key, record in config['roots'].items():
        paths = sorted(record['sources'])
        if any(not base._safe_relative(path) for path in paths): raise ValueError('Unsafe frozen source path')
        request = ''.join(record['commit'] + ':' + path + '\n' for path in paths).encode()
        completed = subprocess.run(['git', '-C', str(REPO), 'cat-file', '--batch'], input=request, capture_output=True, timeout=60)
        if completed.returncode: raise ValueError('Frozen Git objects unavailable')
        data, offset = completed.stdout, 0
        for path in paths:
            end = data.find(b'\n', offset); header = data[offset:end].split(); offset = end + 1
            if len(header) != 3 or header[1] != b'blob': raise ValueError('Invalid Git blob')
            size = int(header[2]); payload = data[offset:offset+size]
            if data[offset+size:offset+size+1] != b'\n': raise ValueError('Truncated Git blob')
            offset += size + 1
            if hashlib.sha256(payload).hexdigest() != record['sources'][path]: issues.append('Source object differs: '+key+':'+path)
        if offset != len(data): raise ValueError('Unexpected Git bytes')
        result[key] = dict(commit=record['commit'], checked_files=len(paths))
    for relative in (SELF, NOTE, *('benchmarks/external/'+name for name in base.HARNESS_NAMES)):
        if sha(REPO / relative) != config['roots']['harness']['sources'].get(relative): issues.append('Replay dependency differs: '+relative)
    return result


def prior_receipts(root, config):
    result = []
    for item in config.get('prior_charge_receipts', []):
        if not base._safe_relative(item['path']) or not item['path'].startswith('prior-charges/') or sha(root/item['path']) != item['sha256']:
            raise ValueError('Prior charge snapshot changed')
        result.extend(base._closed_ledger(root/item['path']))
    if len({r['jid'] for r in result}) != len(result): raise ValueError('Duplicate prior charge')
    if any(not str(r.get('scope','')).startswith('pac_update14') for r in result): raise ValueError('Prior ledger belongs to a different phase')
    if sum(r['wall_s'] for r in result) != config['prior_charged_s']: raise ValueError('Prior charge changed')
    return result


def freeze(args):
    root = args.run_dir
    if any(p.name != '.runner.lock' or p.is_symlink() or not p.is_file() for p in root.iterdir()): raise ValueError('Fresh freeze directory required')
    roots = {}
    for key, path in (('source', args.source_root.resolve()), ('harness', REPO)):
        base.common.clean_tree(path); commit = base.git(path, 'rev-parse', 'HEAD')
        if commit != args.source_commit: raise ValueError('One explicit source/harness commit required')
        roots[key] = dict(path=str(path), commit=commit, sources=manifest(path))
    config = dict(schema='PGM_PAC_UPDATE_FREEZE_14', protocol=protocol(), roots=roots, runtime=runtime_identity(),
                  run_directory=str(root), prior_charge_ledgers=args.prior_charge_ledger)
    base.prior_charge_snapshot(config, root)
    config['prior_charged_s'] = base.inherited.charged_seconds([root/r['path'] for r in config['prior_charge_receipts']])
    prior_receipts(root,config)
    write(root/'JOBS.json', dict(schema='PGM_PAC_UPDATE_JOBS_14', jobs=jobs()))
    config['jobs_sha256'] = sha(root/'JOBS.json')
    if config['prior_charged_s'] + 7 > 600: raise ValueError('No prospective phase allowance remains')
    identity(config); issues = []; archived_sources(config, issues)
    if issues: raise ValueError(str(issues))
    write(root/'FREEZE.json', config); print(json.dumps(dict(frozen=True, cells=84, ceiling_s=600)), flush=True)
    return 0


def load(root):
    config = json.loads((root/'FREEZE.json').read_text())
    if config.get('schema') != 'PGM_PAC_UPDATE_FREEZE_14' or config.get('protocol') != protocol(): raise ValueError('Wrong freeze')
    if set(config['roots']) != {'source', 'harness'} or len({r['commit'] for r in config['roots'].values()}) != 1: raise ValueError('Same-source roots differ')
    if any(len(r['commit'])!=40 or any(c not in '0123456789abcdef' for c in r['commit']) for r in config['roots'].values()): raise ValueError('Full source commit required')
    if sha(root/'JOBS.json') != config['jobs_sha256'] or json.loads((root/'JOBS.json').read_text()) != dict(schema='PGM_PAC_UPDATE_JOBS_14', jobs=jobs()):
        raise ValueError('Frozen matrix changed')
    return config, jobs()


def reference_init(np, k, p):
    value = SimpleNamespace(**{key: np.zeros(k) for key in MOMENTS})
    value.K=k; value.t=0; value.SB=0.0; value.SXX=0.0; value.eps=p['epsilon']
    return value


def reference_update(np, c, X, f):
    """Independent pre-retirement recurrence, never calling Certificate helpers."""
    if c.t < 2: lam = np.full(c.K, .25)
    else:
        t=max(1,c.t); mean_hat=np.where(c.SB>0,np.clip(c.SA/max(c.SB,1e-300),0.,1.),.5)
        mean=(c.SA-mean_hat*c.SB)/t
        variance=np.maximum((c.SXXff-2*mean_hat*c.SXXf+mean_hat*mean_hat*c.SXX)/t-mean*mean,1e-14)
        g=2*max(c.SB/c.t,1e-300)*c.eps; lam=np.clip(g/(variance+g),1e-4,.9)
    B=X.shape[0]; psi=(-np.log1p(-lam)-lam)/4.; t1=c.t+1
    Xf=X[:,None]*f; a=Xf-(c.SA/t1)[None,:]; b=(X-c.SB/t1)[:,None]
    c.A+=lam*Xf.sum(axis=0); c.B+=lam*X.sum(); c.Lam+=B*lam; c.Psi+=B*psi
    c.P+=psi*(a*a).sum(axis=0); ab=a*b
    c.Q+=psi*ab.sum(axis=0); c.Qabs+=psi*np.abs(ab).sum(axis=0); c.R+=psi*(b*b).sum(axis=0)
    c.SA+=Xf.sum(axis=0); c.SB+=X.sum(); c.SXX+=(X*X).sum()
    c.SXXf+=(X[:,None]*Xf).sum(axis=0); c.SXXff+=(Xf*Xf).sum(axis=0); c.t+=B


def state_bits(np, cert, indices):
    return dict(moments={name: hashlib.sha256(np.ascontiguousarray(getattr(cert,name)[indices]).tobytes()).hexdigest() for name in MOMENTS},
                global_state=dict(t=int(cert.t), SB=float(cert.SB).hex(), SXX=float(cert.SXX).hex()))


def cell(args):
    config, inventory = load(args.run_dir); job = next(j for j in inventory if j['job']==args.job)
    folder=args.run_dir/'runs'/job['job']; p=protocol(); result=dict(schema='PGM_PAC_UPDATE_CELL_14',job=job,status='FAILED',errors=[])
    events=folder/'PREFIXES.jsonl'
    def event(value):
        with events.open('a') as stream: stream.write(json.dumps(value,sort_keys=True)+'\n')
    try:
        import numpy as np
        from pgm.algorithms.block import integrated as engine
        expected=Path(config['roots']['source']['path'])/'src/pgm/algorithms/block/integrated.py'
        if Path(engine.__file__).resolve()!=expected.resolve() or sha(expected)!=config['roots']['source']['sources']['src/pgm/algorithms/block/integrated.py']:
            raise ValueError('Imported engine differs')
        result['runtime']=dict(python=sys.version,numpy=np.__version__,byteorder=sys.byteorder,
            source_commit=config['roots']['source']['commit'],module=str(expected),module_sha256=sha(expected),
            thread_environment={k:os.environ.get(k) for k in ENV_KEYS})
        k=job['K']; live=np.array(live_indices(job),dtype=np.int64); stopped=np.array([j for j in range(k) if j not in set(live_indices(job))],dtype=np.int64)
        rng=np.random.Generator(np.random.PCG64(job['seed'])); data=[]; data_hash=hashlib.sha256()
        for _ in range(p['warm_updates']+p['measured_updates']):
            X=rng.random(p['batch']); f=rng.random((p['batch'],k))
            X[::17]=0.; X[1::19]=2.**-900; X[2::23]=1.; f[::31]=0.; f[1::37]=1.
            data_hash.update(X.tobytes()); data_hash.update(f.tobytes()); data.append((X,f))
        result['data_sha256']=data_hash.hexdigest(); result['live_indices']=live.tolist()
        reference=reference_init(np,k,p); reference_update(np,reference,*data[0]); expected_warm=state_bits(np,reference,np.arange(k))
        expected_prefixes=[]
        for X,f in data[1:]:
            reference_update(np,reference,X,f); expected_prefixes.append(state_bits(np,reference,live))
        cert=engine.Certificate(k,p['alpha_total']/k,p['epsilon_numeric'],p['epsilon'],p['schedule'],retirement_kernel=job['kernel'])
        result['certificate_contract']={name:getattr(cert,name) for name in ('K','alpha','eps_num','eps','schedule','retirement_kernel')}
        if not cert.enable_retirement(cert.retirement_bytes(k)): raise ValueError('Retirement metadata refused')
        cert.update_batch(*data[0]); actual_warm=state_bits(np,cert,np.arange(k))
        if actual_warm!=expected_warm: result['errors'].append('warm prefix bit identity')
        for index in stopped.tolist():
            if not cert.retire(index): raise ValueError('Retirement rejected')
        frozen=state_bits(np,cert,stopped)['moments']; before={name:getattr(cert,name) for name in COUNTERS}
        result.update(warm=actual_warm,reference_warm=expected_warm,retired_snapshot=frozen,prefixes=[],update_call_walls_s=[])
        event(dict(prefix=1,warm=True,bits=actual_warm,retired_snapshot=frozen))
        for step,(X,f) in enumerate(data[1:],start=1):
            started=time.perf_counter(); cert.update_batch(X,f); elapsed=time.perf_counter()-started
            actual=state_bits(np,cert,live); retired=state_bits(np,cert,stopped)['moments']
            checks=dict(prefix=step+1,actual=actual,reference=expected_prefixes[step-1],live_global_equal=actual==expected_prefixes[step-1],
                        retired_moments=retired,stopped_at=cert.retired_at[stopped].tolist(),
                        stopped_history_equal=retired==frozen,stopped_prefixes_equal=bool(np.all(cert.retired_at[stopped]==p['batch'])))
            if not all(checks[key] for key in ('live_global_equal','stopped_history_equal','stopped_prefixes_equal')):
                result['errors'].append('prefix '+str(step+1)+' bit/history identity')
            result['prefixes'].append(checks); result['update_call_walls_s'].append(elapsed); event(checks)
        result['counter_deltas']={name:getattr(cert,name)-before[name] for name in COUNTERS}
        result['expected_counter_deltas']=expected_counters(job)
        if result['counter_deltas']!=result['expected_counter_deltas']: result['errors'].append('executed work counters')
        result['update_wall_s']=sum(result['update_call_walls_s']); result['completed_measured_updates']=len(result['prefixes'])
        result['status']='PASS' if not result['errors'] else 'FAILED'
    except Exception as error:
        result['errors'].append(type(error).__name__+': '+str(error)); event(dict(error=result['errors'][-1]))
    result['child_observed_wall_s']=time.monotonic()-PROCESS_STARTED
    write(folder/'result.json',result)
    return 0 if result['status']=='PASS' else 1


def environment(config):
    value={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PGM_NATIVE_CACHE','GBIDI_OWNER_DIR','GBIDI_JID','GBIDI_PARENT_JID')}
    value.update({key:'1' for key in ENV_KEYS}); value.update(PYTHONPATH=str(Path(config['roots']['source']['path'])/'src'),PYTHONHASHSEED='0')
    return value


def command(config,job):
    return [config['runtime']['python'],str(Path(config['roots']['harness']['path'])/SELF),'cell','--run-dir',config['run_directory'],'--job',job['job']]


def supervisor(config,job):
    folder=Path(config['run_directory'])/'runs'/job['job']; env=environment(config)
    result=[config['runtime']['python'],str(Path(config['roots']['harness']['path'])/'benchmarks/external/strict_supervisor.py'),
        '--ledger',str(Path(config['run_directory'])/'RECEIPTS.jsonl'),'--scope','pac_update14','--job',job['job'],
        '--timeout','5','--mem-gib','3','--interval','.01','--cwd',config['roots']['source']['path'],
        '--stdout',str(folder/'stdout.log'),'--stderr',str(folder/'stderr.log')]
    for key in ENV_KEYS: result+=['--env',key+'='+env[key]]
    return result+['--',*command(config,job)]


def cell_record(job,folder,receipt):
    result=None; error=None
    if (folder/'result.json').is_file():
        try: result=json.loads((folder/'result.json').read_text())
        except (ValueError,OSError) as exception: error=type(exception).__name__
    return dict(job=job['job'],binding=job,outcome=receipt['outcome'],returncode=receipt['returncode'],receipt_jid=receipt['jid'],
        wall_s=receipt['wall_s'],peak_tree_rss_bytes=receipt['peak_tree_rss_bytes'],result_status=result.get('status') if isinstance(result,dict) else None,
        result_read_error=error,artifact_sha256={name:sha(folder/name) for name in ('launch.json','result.json','PREFIXES.jsonl','stdout.log','stderr.log','supervisor.log') if (folder/name).is_file()})


def run(args):
    root=args.run_dir; config,inventory=load(root); identity(config); ledger=root/'RECEIPTS.jsonl'; prior=prior_receipts(root,config)
    rows=[json.loads(p.read_text()) for p in (root/'runs').glob('*/cell.json')]; receipts=base.checks.receipts(ledger)
    if (rows or receipts) and not args.continue_run: raise ValueError('Explicit completed-prefix continuation required')
    if base.validation.validate_execution_order(inventory,base._events(ledger)): raise ValueError('Run ledger is not a closed serial prefix')
    base.inherited.check_execution_prefix(inventory,[r['job'] for r in rows],receipts)
    for job in inventory:
        folder=root/'runs'/job['job']
        if (folder/'cell.json').is_file():
            if json.loads((folder/'cell.json').read_text())!=cell_record(job,folder,base.inherited.terminal_receipt(ledger,job['job'])): raise ValueError('Prior cell changed')
            continue
        if folder.exists() or any(e.get('job')==job['job'] for e in base._events(ledger)): raise ValueError('First attempted cell cannot be rerun')
        identity(config); charged=sum(r['wall_s'] for r in prior+base.checks.receipts(ledger))
        if charged+7>600:
            write(root/'BUDGET_STOP.json',dict(status='INCOMPLETE',charged_s=charged,next_job=job['job'])); return 2
        folder.mkdir(parents=True); env=environment(config); sup=supervisor(config,job)
        write(folder/'launch.json',dict(job=job,command=command(config,job),supervisor=sup,environment={k:env[k] for k in ENV_KEYS}))
        with (folder/'supervisor.log').open('xb') as stream: subprocess.run(sup,cwd=config['roots']['harness']['path'],env=env,stdout=stream,stderr=stream,check=False)
        identity(config); record=cell_record(job,folder,base.inherited.terminal_receipt(ledger,job['job'])); write(folder/'cell.json',record)
        print(json.dumps({k:record[k] for k in ('job','outcome','result_status','wall_s')}),flush=True)
    return 0


def result_faults(config,job,result):
    faults=[]; p=protocol(); runtime=result.get('runtime',{}); prefix=result.get('prefixes',[])
    if result.get('schema')!='PGM_PAC_UPDATE_CELL_14' or result.get('job')!=job: faults.append('result binding')
    if result.get('certificate_contract')!=dict(K=job['K'],alpha=p['alpha_total']/job['K'],eps_num=p['epsilon_numeric'],
            eps=p['epsilon'],schedule=p['schedule'],retirement_kernel=job['kernel']): faults.append('certificate contract')
    expected_module=str(Path(config['roots']['source']['path'])/'src/pgm/algorithms/block/integrated.py')
    if runtime!=dict(python=config['runtime']['python_version'],numpy=config['runtime']['numpy_version'],byteorder=config['runtime']['byteorder'],
        source_commit=config['roots']['source']['commit'],module=expected_module,module_sha256=config['roots']['source']['sources']['src/pgm/algorithms/block/integrated.py'],
        thread_environment={k:environment(config)[k] for k in ENV_KEYS}): faults.append('runtime binding')
    if result.get('status')!='PASS' or result.get('errors'): faults.append('child failure')
    if result.get('live_indices')!=live_indices(job) or result.get('warm')!=result.get('reference_warm'): faults.append('warm/layout identity')
    if len(prefix)!=32 or result.get('completed_measured_updates')!=32: faults.append('incomplete measured prefix')
    for index,item in enumerate(prefix,start=2):
        if item.get('prefix')!=index or item.get('actual')!=item.get('reference') or any(item.get(k) is not True for k in ('live_global_equal','stopped_history_equal','stopped_prefixes_equal')): faults.append('prefix identity')
        if item.get('retired_moments')!=result.get('retired_snapshot') or item.get('stopped_at')!=[p['batch']]*(job['K']-job['live']): faults.append('stopped history binding')
        if item.get('actual',{}).get('global_state',{}).get('t')!=index*p['batch']: faults.append('completed global prefix')
    if result.get('counter_deltas')!=expected_counters(job) or result.get('expected_counter_deltas')!=expected_counters(job): faults.append('work counters')
    walls=result.get('update_call_walls_s',[])
    if len(walls)!=32 or any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in walls) or sum(walls)!=result.get('update_wall_s'): faults.append('update clock')
    return faults


def analyze(args):
    root=args.run_dir; config,inventory=load(root); issues=[]; sources=archived_sources(config,issues)
    events=base._events(root/'RECEIPTS.jsonl'); receipts=base.checks.receipts(root/'RECEIPTS.jsonl'); prior=prior_receipts(root,config)
    order_faults=base.validation.validate_execution_order(inventory,events)
    pending=[fault for fault in order_faults if fault=='Unclosed outer START']
    issues += [fault for fault in order_faults if fault not in pending]
    starts=defaultdict(list); ends=defaultdict(list)
    for e in events:
        if e.get('kind')=='START': starts[e['job']].append(e)
    for r in receipts: ends[r['job']].append(r)
    charged=0.; seen=set()
    for r in prior+receipts:
        if r.get('jid') in seen: issues.append('Duplicate receipt')
        seen.add(r.get('jid')); wall=r.get('wall_s'); timeout=r.get('timeout_s')
        if type(wall) not in (int,float) or not math.isfinite(wall) or wall<0: raise ValueError('Invalid receipt wall')
        if type(timeout) not in (int,float) or not math.isfinite(timeout) or timeout<0 or charged+timeout+2>600: issues.append('Prospective ceiling exceeded')
        if r.get('cleanup_unresolved') is not False or r.get('group_empty_at_receipt') is not True or r.get('nested_groups_live_at_receipt')!=0: issues.append('Unclosed cleanup')
        charged+=wall
    expected={j['job']:j for j in inventory}; rows={}; results={}
    for folder in (root/'runs').glob('*'):
        if folder.name not in expected or not folder.is_dir(): issues.append('Unplanned raw folder: '+folder.name)
    for path in sorted((root/'runs').glob('*/cell.json')):
        row=json.loads(path.read_text()); name=row.get('job')
        if name not in expected or name in rows or path.parent.name!=name or len(starts[name])!=1 or len(ends[name])!=1:
            issues.append('Unbound recorded cell: '+str(name)); continue
        rows[name]=row; job=expected[name]; start=starts[name][0]; receipt=ends[name][0]
        if row!=cell_record(job,path.parent,receipt): issues.append('Raw/receipt binding: '+name)
        launch=json.loads((path.parent/'launch.json').read_text()); env=environment(config)
        if launch!=dict(job=job,command=command(config,job),supervisor=supervisor(config,job),environment={k:env[k] for k in ENV_KEYS}): issues.append('Launch binding: '+name)
        if start.get('cmd')!=command(config,job) or start.get('cwd')!=config['roots']['source']['path'] or start.get('jid')!=receipt.get('jid'): issues.append('Start binding: '+name)
        if any(r.get('scope')!='pac_update14' or r.get('timeout_s')!=5 or r.get('mem_cap_gib')!=3 for r in (start,receipt)): issues.append('Resource binding: '+name)
        if (path.parent/'result.json').is_file() and not row['result_read_error']:
            result=json.loads((path.parent/'result.json').read_text()); results[name]=result
            issues.extend(name+': '+fault for fault in result_faults(config,job,result))
            if base._events(path.parent/'PREFIXES.jsonl')!=[dict(prefix=1,warm=True,bits=result.get('warm'),retired_snapshot=result.get('retired_snapshot'))]+result.get('prefixes',[]): issues.append('Prefix raw log differs: '+name)
        if receipt['outcome']!='COMPLETED' or receipt['returncode']!=0 or receipt['wall_s']>5 or name not in results: issues.append('Nonanswer/failed child: '+name)
    pairs=[]
    for pair_id in dict.fromkeys(j['pair_id'] for j in inventory):
        selected={j['kernel']:j['job'] for j in inventory if j['pair_id']==pair_id}; values={k:results.get(n) for k,n in selected.items()}
        known=all(v is not None and selected[k] in rows and rows[selected[k]]['outcome']=='COMPLETED'
                  and rows[selected[k]]['returncode']==0 and rows[selected[k]]['wall_s']<=5
                  and not result_faults(config,expected[selected[k]],v) for k,v in values.items())
        arithmetic_equal=None
        if known:
            a,b=values['masked'],values['vectorized']
            arithmetic_equal=all(a.get(k)==b.get(k) for k in ('data_sha256','live_indices','warm','retired_snapshot','prefixes'))
            if not arithmetic_equal: issues.append('Paired bits/data differ: '+pair_id)
        pair=dict(pair_id=pair_id,jobs=selected,arithmetic_equal=arithmetic_equal,
            full_child_wall_s={k:rows[n]['wall_s'] if n in rows else None for k,n in selected.items()},
            update_wall_s={k:v.get('update_wall_s') if v else None for k,v in values.items()},
            outcome={k:rows[n]['outcome'] if n in rows else None for k,n in selected.items()})
        pair['vectorized_over_masked_update_ratio']=values['vectorized']['update_wall_s']/values['masked']['update_wall_s'] if known and arithmetic_equal and values['masked']['update_wall_s']>0 else None
        pairs.append(pair)
    complete=len(rows)==len(receipts)==84 and not pending
    if charged>600: issues.append('Phase ceiling exceeded')
    report=dict(schema='PGM_PAC_UPDATE_ANALYSIS_14',validity='FAIL' if issues else 'PASS' if complete else 'INCOMPLETE',
        completeness='PASS' if complete else 'INCOMPLETE',expected_cells=84,recorded_cells=len(rows),issues=sorted(set(issues)),pending_evidence=pending,
        source_objects=sources,freeze_sha256=sha(root/'FREEZE.json'),jobs_sha256=sha(root/'JOBS.json'),receipts_sha256=sha(root/'RECEIPTS.jsonl') if (root/'RECEIPTS.jsonl').is_file() else None,
        charged_s=charged,ceiling_s=600,pairs=pairs,failed_cells=[r['job'] for r in rows.values() if r['outcome']!='COMPLETED' or r['returncode']!=0 or r['wall_s']>5 or r['result_status']!='PASS'],
        outcomes=dict(Counter(r['outcome'] for r in rows.values())),results=results,
        note='Fixed-prefix synthetic update diagnostic only. All first failures remain charged. Missing state is unknown. No inference coverage, production dispatch, or timing dominance claim.')
    write(root/'ANALYSIS.json',report); write(root/'PAIRS.json',pairs)
    lines=['# PAC update diagnostic','',f"Validity: {report['validity']}. Recorded: {len(rows)}/84. Charged: {charged}/600 seconds.",'',
        '| Case/repeat | Bit identity | Masked update seconds | Vectorized update seconds | Masked child seconds | Vectorized child seconds |',
        '|---|---|---:|---:|---:|---:|']
    for p in pairs: lines.append('| '+p['pair_id']+' | '+str(p['arithmetic_equal'])+' | '+str(p['update_wall_s']['masked'])+' | '+str(p['update_wall_s']['vectorized'])+' | '+str(p['full_child_wall_s']['masked'])+' | '+str(p['full_child_wall_s']['vectorized'])+' |')
    (root/'REPORT.md').write_text('\n'.join(lines+['',report['note']])+'\n'); print(json.dumps({k:report[k] for k in ('validity','recorded_cells','charged_s')}),flush=True)
    return 0 if report['validity']=='PASS' else 1


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('action',choices=('freeze','run','cell','analyze','verify'))
    parser.add_argument('--run-dir',required=True,type=Path); parser.add_argument('--source-root',type=Path); parser.add_argument('--source-commit')
    parser.add_argument('--job'); parser.add_argument('--continue-run',action='store_true'); parser.add_argument('--prior-charge-ledger',action='append',default=[])
    args=parser.parse_args(argv); args.run_dir=args.run_dir.expanduser().resolve()
    if args.action=='freeze' and (args.source_root is None or args.source_commit is None): parser.error('freeze requires clean source root and full commit')
    if args.action=='cell':
        if not args.job: parser.error('cell requires frozen job')
        return cell(args)
    with base.inherited.exclusive_run(args.run_dir):
        if args.action=='verify': config,_=load(args.run_dir); identity(config); return 0
        return globals()[args.action](args)


if __name__=='__main__': raise SystemExit(main())
