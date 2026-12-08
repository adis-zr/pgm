"""No children. Internal time limit set before exec by own.py."""
import sys, time, runpy
def prohibit(event,args):
    if event in {'os.fork','os.forkpty','os.exec','os.system','os.posix_spawn','subprocess.Popen'}:
        raise PermissionError(event)
sys.addaudithook(prohibit)
sys.path.insert(0,'src')
DEADLINE=time.monotonic()+105
case=sys.argv[1]
if case in ('bounds','inventory'):
    runpy.run_path('research/promedas37/'+case+'.py',run_name='__main__')
else:
    from probes import run
    run(case,DEADLINE)
