"""Bounded buffered process observations for the actual cold CLI/worker path.

Loaded only by the benchmark's explicit PYTHONPATH entry and environment flag.
No observation is a publication or deadline authority. Samples perturb execution;
all scored comparisons disable this probe.
"""
import os
import sys
import time

_entry=(time.perf_counter(),time.process_time())
_events=[];_samples=[];_gc_events=[];_dropped=0;_role='unknown';_phase='interpreter_startup'
_profile=None;_gc_start=None;_old_handler=None


def snapshot():
    import gc
    import resource
    u=resource.getrusage(resource.RUSAGE_SELF)
    return dict(wall_s=time.perf_counter(),cpu_s=time.process_time(),
        user_s=u.ru_utime,system_s=u.ru_stime,minor_faults=u.ru_minflt,major_faults=u.ru_majflt,
        voluntary_switches=u.ru_nvcsw,involuntary_switches=u.ru_nivcsw,
        allocated_blocks=sys.getallocatedblocks(),gc_counts=gc.get_count(),
        gc_collections=[x['collections'] for x in gc.get_stats()])


def event(name,**fields):
    global _role,_phase,_dropped
    if name=='controller.run':_role='controller'
    elif name=='worker.run':_role='worker'
    elif name=='supervisor.entry':_role='supervisor'
    if name.endswith('.begin') or name.endswith('.run'):_phase=name
    if len(_events)<512:_events.append(dict(event=name,fields=fields,**snapshot()))
    else:_dropped+=1


def sample(signum,frame):
    global _dropped
    if len(_samples)>=2000:_dropped+=1;return
    stack=[]
    while frame is not None and len(stack)<32:
        stack.append((frame.f_code.co_filename,frame.f_code.co_name,frame.f_lineno));frame=frame.f_back
    _samples.append(dict(wall_s=time.perf_counter(),cpu_s=time.process_time(),phase=_phase,stack=stack))


def collection(phase,info):
    global _gc_start
    if phase=='start':_gc_start=(time.perf_counter(),time.process_time(),_phase)
    elif _gc_start is not None:
        if len(_gc_events)<512:
            _gc_events.append(dict(phase=_gc_start[2],wall_s=time.perf_counter()-_gc_start[0],
                cpu_s=time.process_time()-_gc_start[1],generation=info['generation'],
                collected=info.get('collected'),uncollectable=info.get('uncollectable')))
        _gc_start=None


def wrap(function,name):
    from functools import wraps
    @wraps(function)
    def measured(*args,**kwargs):
        event(name+'.begin')
        try:return function(*args,**kwargs)
        finally:event(name+'.end')
    return measured


class Loader:
    def __init__(self,original):self.original=original
    def create_module(self,spec):return self.original.create_module(spec)
    def exec_module(self,module):
        self.original.exec_module(module)
        for name in ('inspect_model','candidate_plan','run_attempt','assemble','solve'):
            setattr(module,name,wrap(getattr(module,name),'controller.'+name))
    def __getattr__(self,name):return getattr(self.original,name)


class Finder:
    def find_spec(self,fullname,path=None,target=None):
        if fullname!='pgm.switchboard':return None
        from importlib.machinery import PathFinder
        spec=PathFinder.find_spec(fullname,path,target)
        if spec is not None:spec.loader=Loader(spec.loader)
        return spec


def finish():
    import signal
    signal.setitimer(signal.ITIMER_REAL,0)
    if _profile is not None:_profile.disable()
    event('process.atexit')
    import json
    path=os.path.join(os.environ['PGM_COST_TRACE_DIR'],str(os.getpid()))
    if _profile is not None:_profile.dump_stats(path+'.prof')
    with open(path+'.json','w') as stream:
        json.dump(dict(schema='pgm.buffered-cost-probe/1',pid=os.getpid(),role=_role,
            argv=sys.argv,entry_wall_s=_entry[0],entry_cpu_s=_entry[1],sample_interval_s=.005,
            events=_events,samples=_samples,collections=_gc_events,truncated=_dropped,
            note='Diagnostic overhead included; final dump excluded from recorded phases; not scored timing'),stream)


def install():
    global _profile,_old_handler
    import atexit
    import gc
    import signal
    if signal.getitimer(signal.ITIMER_REAL)!=(0.,0.):
        raise RuntimeError('diagnostic refuses to replace an existing timer')
    event('probe.entry')
    sys.meta_path.insert(0,Finder())
    gc.callbacks.append(collection)
    _old_handler=signal.signal(signal.SIGALRM,sample)
    atexit.register(finish)
    signal.setitimer(signal.ITIMER_REAL,.005,.005)
    if os.environ.get('PGM_COST_PROFILE')=='1':
        import cProfile
        _profile=cProfile.Profile();_profile.enable()
    from pgm.runtime import observations
    original=observations.emit
    def emit(name,**fields):
        event(name,**fields);return original(name,**fields)
    observations.emit=emit
