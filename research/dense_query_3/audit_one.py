"""Cold offline audit of one sealed attempt, independent of pgm and the worker."""
import importlib.util
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from meter import write, require, envelope
import verify, cost


def read(path):
    return verify.decode(path.read_bytes())


def sources(slot):
    return [(slot/p).read_bytes() for p in ('model.uai','model.uai.evid','query.json')]




def prefix_match(path,rec):
    """The retained pre-solve snapshot has to be a prefix of terminal work.

    Initial dispatch is followed by zero or more atomic pre-advance writes.
    A resume may add batches and look rows, never rewrite earlier ones.
    This consistency test is in addition to direct inversion of each look.
    """
    before = read(path)
    verify.match(before, outcome='PENDING',reason='in progress',answers=[],guarantee='NONE',
                 dispatch=rec['dispatch'],binding=rec['binding'],arm=rec['arm'],
                 query_sha256=rec['query_sha256'],budget=rec['budget'])
    sizes = rec['prefix_bytes']
    require(path.stat().st_size==(sizes[-1] if sizes else rec['initial_prefix_bytes']),
            'retained prefix size')
    verify.same(before['prefix_bytes'],sizes[:-1], 'prior prefix sizes')
    for key in ('gates','transitions','phases'):
        verify.same(before[key],rec[key][:len(before[key])],'prefix '+key)
    for name,call in before['calls'].items():
        final = rec['calls'][name]
        for key,value in call.items():
            if key!='result':
                verify.same(value,final[key],'prefix '+key)
        if 'result' not in call:
            continue
        if rec['arm'] in ('A','F'):
            verify.same(call['result'],final['result'],'prefix result')
            continue
        old = call['result']['mechanism']['joint_field']
        current = final['result']['mechanism']['joint_field']
        for key in ('handle','problem','binding','coefficient_sha256','opened','gram_b64',
                    'burn','burn_completed','sites','coefficients_b64'):
            verify.same(old[key],current[key],'prefix field '+key)
        for key in ('batches','history','tick_history','looks'):
            verify.same(old[key],current[key][:len(old[key])],'prefix field '+key)


def inspect(slot,arm,native):
    """Bind positive evidence of dispatch, interruption and terminal transport.

    A durable initial prefix never proves absence of later work. The monitor
    has to substantiate the censored suffix. A successful exit always requires
    a terminal receipt, including if no solver was dispatched.
    """
    model,evidence,query = sources(slot)
    sup = read(slot/'supervision.json')
    envelope(sup,short=sup['budget_s']==.001,forced=sup['violation']=='forced')
    answer,prefix,pub,dispatch,refusal = [slot/(key+'.json') for key in
                ('answer','prefix','publication','dispatch','nondispatch')]
    interrupted = bool(sup['violation'] in ('forced','memory','late','watchdog')
                        and sup['kill_at'] is not None and sup['exit']==-9
                        and sup['pid'] in sup['killed_pids'])
    require(sup['exit']==0 or interrupted,'unexplained worker exit')
    if not answer.exists():
        require(interrupted and not pub.exists(),'absent dispatched terminal record')
        require(dispatch.exists() and prefix.exists() and not refusal.exists(),
                'missing dispatched prefix evidence')
        rec = read(prefix)
        checked = verify.check_prefix(model,evidence,query,arm,rec,native,sup['budget_s'])
        checked.update(complete=False,reason='censored interruption',disposition='INTERRUPTED')
    else:
        rec = read(answer)
        checked = verify.check(model,evidence,query,arm,rec,native,sup['budget_s'])
        if pub.exists():
            p = read(pub)
            require(p['cutoff']==sup['cutoff'] and p['bytes']==answer.stat().st_size and
                    rec['transitions'][-1]['at']<=p['visible']<=sup['end'] and
                    p['timely'] is (p['visible']<=p['cutoff']), 'publication or clock binding')
            if not p['timely']:
                checked['complete'] = False
        else:
            require(interrupted,'missing publication record')
        if interrupted:
            checked.update(complete=False,disposition='INTERRUPTED',reason='censored interruption')
    require(rec['budget']['start']==sup['start'] and rec['budget']['cutoff']==sup['cutoff'],
            'worker clock binding')
    if 'dispatch' in rec:
        require(dispatch.exists() and not refusal.exists(),'dispatch evidence')
        verify.same(read(dispatch),rec['dispatch'],'dispatch evidence')
        if answer.exists():
            prefix_match(prefix,rec)
        require(rec['dispatch']['at']<=sup['end'] and
                (not interrupted or rec['dispatch']['at']<=sup['kill_at']), 'dispatch timing')
    else:
        require(refusal.exists() and not dispatch.exists() and 'nondispatch' in rec,
                'non-dispatch evidence')
        verify.same(read(refusal),rec['nondispatch'],'non-dispatch evidence')
    isolated = read(slot/'isolation.json')
    require(isolated['isolated'] and isolated['pid']==sup['pid'],'worker isolation')
    for part,call in rec['calls'].items():
        if 'binding' in call:
            require(verify.digest((slot/(part+'.uai')).read_bytes())==call['binding']['model_sha256'],
                    'stored submodel')
    if not sup['ok']:
        checked['complete'] = False
    return rec,checked


def run(slot,arm,native,out):
    require(__debug__ and importlib.util.find_spec('pgm') is None,'inference package reachable or optimized')
    rec,checked = inspect(slot,arm,native)
    write(out/'audit.json',checked)
    model,evidence,query = sources(slot)
    work = cost.account(model,evidence,verify.decode(query)['sites'],rec,arm,
                        supervision=read(slot/'supervision.json'),audit=read(out/'audit.json'),directory=slot)
    write(out/'cost.json',work)
    require(not work['discrepancies'],str(work['discrepancies']))
    require(not any(n.split('.')[0] in ('pgm','producer','observed') for n in sys.modules),
            'producer import')
    print('AUDITED',arm,checked['verified'],checked['complete'],work.get('core_products'))


if __name__=='__main__':
    run(Path(sys.argv[1]),sys.argv[2],read(Path(sys.argv[3])),Path.cwd())
