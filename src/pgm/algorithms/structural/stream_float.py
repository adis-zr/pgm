"""Native certified binary64 counterpart to stream.py's exact reference.

Per-node invariant: (1-u)^E * exact <= computed <= (1+u)^E * exact,
with source E=1, addition max(E)+1 and multiplication sum(E)+1.
Stable current-leaf product trees make Gray transitions independent of previous
rounding errors. Every arithmetic output is checked for normal range and the
FP environment is checked before entry and periodically. For r=Nhat/Zhat and
 delta=(E_N+E_Z)u < 1/2, exact normalized p is in
 [(1-delta)r, r/(1-delta)], evaluated as exact Fractions.
The C++ arithmetic implementation is part of the qualified trusted boundary;
this is not an independent numerical proof from an untrusted producer.
"""
from fractions import Fraction as F
from pathlib import Path
import ctypes as C
import time,subprocess,hashlib,math,sys,json,os
from pgm.algorithms.structural import stream

U=F(1,2**53)
NATIVE_MEMORY_LIMIT=512*1024*1024
LEAF_DIAGNOSTIC_RECORD_BYTES=4096
LEAF_DIAGNOSTIC_BYTE_LIMIT=64*1024
LEAF_DIAGNOSTIC_RECORD_LIMIT=LEAF_DIAGNOSTIC_BYTE_LIMIT//LEAF_DIAGNOSTIC_RECORD_BYTES
INVARIANCE_COUNTERS=('leaf_schedule_comparisons','leaf_schedule_invariant','leaf_schedule_varying',
                     'omitted_tree_updates','omitted_tree_mults','dense_axis_flips','sparse_axis_flips','leaf_schedule_complete')

def _invariance_metadata_bound(m,n):
 if type(m) is not int or type(n) is not int or m<0 or n<0 or m>=63 or n>2**28 or m*n>(2**31-1)//4:
  raise stream.UnsupportedError('native invariance schedule dimension limit')
 bound=4096+16*(m+1)+8*m*n
 if bound>=1<<64:raise stream.UnsupportedError('native invariance metadata count domain')
 return bound
from pgm.runtime.resources import native_cache_dir, writable_home
BASE=Path(__file__).resolve().parent
LIB=Path(writable_home(BASE))/'libstream_kernel.so'
FLAGS=['-O3','-std=c++17','-shared','-fPIC','-fno-fast-math','-ffp-contract=off','-frounding-math']
class RangeError(ValueError):
 def __init__(self,message,stats=None):
  super().__init__(message); self.stats=dict(stats or {})

def build(deadline=None):
 src=BASE/'stream_kernel.cpp'; record=Path(writable_home(BASE))/'stream_build.json'
 stream._check(deadline, {'phase':'native_build'})
 sh=hashlib.sha256(src.read_bytes()).hexdigest()
 previous={}
 if record.exists():
  try:previous=json.loads(record.read_text())
  except (ValueError,OSError):pass
 binary_sha=hashlib.sha256(LIB.read_bytes()).hexdigest() if LIB.exists() else None
 if previous.get('source_sha256')!=sh or previous.get('compiler_flags')!=FLAGS or previous.get('binary_sha256')!=binary_sha or binary_sha is None:
  temp=LIB.with_name(LIB.name+'.tmp_'+str(os.getpid()))
  try:
   remaining=None if deadline is None else max(0.001,deadline-time.monotonic())
   p=subprocess.run([os.environ.get('CXX','g++'),*FLAGS,str(src),'-o',str(temp)],capture_output=True,text=True,timeout=remaining)   # HOST BUILD ADAPTER: the compiler is recorded in stream_build.json (Apple: g++ is clang)
   if p.returncode:raise RuntimeError(p.stderr)
   stream._check(deadline, {'phase':'native_build'})
   temp.replace(LIB)
  except subprocess.TimeoutExpired:
   raise stream.DeadlineExceeded({'phase':'native_build'})
  finally:temp.unlink(missing_ok=True)
  previous={'source_sha256':sh,'binary_sha256':hashlib.sha256(LIB.read_bytes()).hexdigest(),'compiler_flags':FLAGS}
  record.write_text(json.dumps(previous,indent=2)+'\n')
 stream._check(deadline, {'phase':'native_build'})
 return previous

def _load_verified(provenance,deadline=None):
 """Load an immutable hash-addressed path, never the replaceable build target.

 dlopen may cache a handle by pathname across recompilations. Giving each binary
 digest its own checked pathname binds the actual handle to reported bytes even
 after a second build (or module reload) in the same Python process.
 """
 stream._check(deadline, {'phase':'native_load'})
 digest=provenance['binary_sha256']
 if len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest):
  raise RuntimeError('invalid binary identity')
 cache=Path(native_cache_dir(BASE));cache.mkdir(parents=True,exist_ok=True)
 path=cache/('stream_'+digest+'.so')
 if not path.exists():
  binary=LIB.read_bytes()
  if hashlib.sha256(binary).hexdigest()!=digest:
   raise RuntimeError('native binary changed between build and load')
  temp=path.with_name(path.name+'.tmp_'+str(os.getpid()))
  try:
   temp.write_bytes(binary);temp.replace(path)
  finally:temp.unlink(missing_ok=True)
 if hashlib.sha256(path.read_bytes()).hexdigest()!=digest:
  raise RuntimeError('hash-addressed native binary failed identity check')
 stream._check(deadline, {'phase':'native_load'})
 lib=C.CDLL(str(path))
 provenance['loaded_binary_path']=str(path)
 provenance['loader_binding']='immutable binary SHA256 pathname; bytes verified before dlopen'
 return lib

def _convert(q):
 try:x=float(q)
 except OverflowError:raise RangeError('source conversion overflow')
 if q==0:
  if x!=0:raise AssertionError('zero conversion')
  return x
 if not math.isfinite(x) or x<2*sys.float_info.min or x>sys.float_info.max/2:
  raise RangeError('source conversion range')
 if not (1-U)*q<=F(x)<=(1+U)*q:raise AssertionError('source relative conversion bound')
 return x

def solve(model,deadline=None,query_variables=None,*,invariant_updates=True):
 """Certify selected complete variable rows without projecting normalization.

 A proper query subset omits unused native numerator recovery.  None and the
 complete free-variable set use the unchanged all-marginal arithmetic path.
 Every connected component still establishes strictly positive total mass.
 Static binary-axis bit invariance may omit repeated tree updates; explicit
 invariant_updates=False keeps the original native arithmetic reference.
 """
 if type(invariant_updates) is not bool:raise ValueError('invariant_updates must be Boolean')
 selected=None
 if query_variables is not None:
  from pgm.algorithms.structural.cex_executor import normalize_query_variables
  selected=normalize_query_variables(query_variables,model['cards'],model.get('evidence',{}))
 selected_set=None if selected is None else frozenset(selected)
 impl=time.get_clock_info('monotonic').implementation
 if not ((sys.platform.startswith('linux') and 'CLOCK_MONOTONIC' in impl) or (sys.platform=='darwin' and 'mach_absolute_time' in impl)):
  raise stream.UnsupportedError('native shared absolute clock contract requires Linux CLOCK_MONOTONIC or Apple mach_absolute_time (=CLOCK_UPTIME_RAW); host: %s' % impl)   # HOST CLOCK ADAPTER (shared by both arms)
 start=time.monotonic();build_start=time.monotonic(); provenance=build(deadline);lib=_load_verified(provenance,deadline);build_s=time.monotonic()-build_start
 stats={'solver':'certified_binary64_product_tree_stream','build_s':build_s,
        'configurations':0,'adds':0,'mults':0,'tree_updates':0,'source_conversions_checked':0,
        'recognition_s':0.0,'conversion_s':0.0,'execution_s':0.0,'publication_s':0.0,
        'invariant_updates_requested':invariant_updates,
        'leaf_invariance':{'schema':'binary64-leaf-axis-invariance-1','components':[],
          'total_components':None,'processed_components':0,'retained_components':0,'dropped_components':0,
          'retained_record_bound_bytes':0,'record_limit':LEAF_DIAGNOSTIC_RECORD_LIMIT,
          'record_byte_limit':LEAF_DIAGNOSTIC_BYTE_LIMIT,'record_bytes':LEAF_DIAGNOSTIC_RECORD_BYTES,
          'detail_scope':'Bounded first-component prefix only; totals and native counters cover every processed component.',
          'status_counts':{'ACTIVE':0,'LOCAL_MEMORY':0,'DISABLED':0},
          'counter_scope':'Actual recognition visits and handled-transition omissions; a refused prefix is not a completed certificate.',
          'meaning':'Converted source bits with equal E1 labels, not exact factor independence or support reduction.'}}
 for name in INVARIANCE_COUNTERS:stats[name]=0
 cards,ev,unary,edges,graph,comps=stream._prepare(model,deadline,stats)
 stats['leaf_invariance']['total_components']=len(comps)
 stats['recognition_s']=time.monotonic()-start-build_s
 if selected is not None:
  stats.update(query_projection=True,query_variables=list(selected),recovered_variables=[],
               recovery_counter_scope='completed components',recovery_adds=0,numerator_mults=0,suffix_mults=0,
               full_recovery_adds=0,full_recovery_mults=0,omitted_recovery_adds=0,omitted_recovery_mults=0)
 dp=C.POINTER(C.c_double);ip=C.POINTER(C.c_uint64)
 native_signature=[C.c_int,C.c_int,dp,dp,dp,C.c_double,dp,ip,dp,ip,ip]
 if selected is not None:native_signature=native_signature+[C.POINTER(C.c_uint8)]
 ans=[None]*len(cards);intervals=[None]*len(cards);certs=[]
 for v,a in ev.items():
  if selected_set is not None and v not in selected_set:continue
  ans[v]=[F(int(j==a)) for j in range(cards[v])];intervals[v]=[(p,p) for p in ans[v]]
 for aa,bb in comps:
  stream._check(deadline,stats)
  if len(aa)>=63:raise stream.UnsupportedError('native configuration counter exceeds 62 conditioned variables')
  m,n=len(aa),len(bb)
  # Guard every int expression in the C ABI and price native buffers before allocation.
  if n>2**28 or m*n>(2**31-1)//4:
   raise stream.UnsupportedError('native table indexing dimension limit')
  treebase=1
  while treebase<m+1:treebase*=2
  event_bound=(2*n+1)*(2*treebase)+(1<<m)*((2*n+1)*(treebase.bit_length()+1)+8*n+2*m+8)
  stats['native_event_counter_bound']=max(stats.get('native_event_counter_bound',0),event_bound)
  if event_bound>=1<<64:
   raise stream.UnsupportedError('native event counter bound exceeds uint64; exact route remains available')
  native_bound=2*n*(2*treebase*16+128)+4*m*n*8+256*(m+n+1)
  if selected is not None:native_bound+=m+n+3*8  # ctypes mask and three extra counters; no extra kernel heap buffers
  if native_bound>NATIVE_MEMORY_LIMIT:
   raise stream.UnsupportedError('native working-buffer reservation exceeds 512 MiB; exact route remains available')
  schedule_bound=_invariance_metadata_bound(m,n) if invariant_updates else 0
  schedule_cap=NATIVE_MEMORY_LIMIT-native_bound
  scheduled=invariant_updates and schedule_bound<=schedule_cap
  schedule_status='ACTIVE' if scheduled else 'LOCAL_MEMORY' if invariant_updates else 'DISABLED'
  diagnostic=stats['leaf_invariance'];diagnostic['processed_components']+=1
  diagnostic['status_counts'][schedule_status]+=1
  schedule_record=None
  if diagnostic['retained_components']<LEAF_DIAGNOSTIC_RECORD_LIMIT:
   schedule_record=dict(conditioned=m,independent=n,status=schedule_status,
       metadata_bound_bytes=schedule_bound,available_metadata_bytes=schedule_cap,
       base_native_allocation_bound_bytes=native_bound,recognition_complete=False,counters=None)
   diagnostic['components'].append(schedule_record);diagnostic['retained_components']+=1
   diagnostic['retained_record_bound_bytes']+=LEAF_DIAGNOSTIC_RECORD_BYTES
  else:diagnostic['dropped_components']+=1
  if scheduled:native_bound+=schedule_bound
  stats['native_allocation_bound_bytes']=max(stats.get('native_allocation_bound_bytes',0),native_bound)
  name=('stream_run_invariant' if selected is None else 'stream_run_query_invariant') if scheduled else ('stream_run' if selected is None else 'stream_run_query')
  fn=getattr(lib,name);fn.argtypes=native_signature+([C.c_uint64] if scheduled else []);fn.restype=C.c_int
  convstart=time.monotonic();aidx={v:i for i,v in enumerate(aa)};bidx={v:i for i,v in enumerate(bb)}
  def cvtable(xs):
   scale=max(xs)
   if not scale:raise ValueError('zero component unary mass')
   try:result=[_convert(F(x,scale)) for x in xs]
   except RangeError as ex:
    stats['elapsed_s']=time.monotonic()-start;ex.stats=dict(stats);raise
   stats['source_conversions_checked']+=len(xs)
   return result
  phi=[x for v in aa for x in cvtable(unary[v])];rho=[x for v in bb for x in cvtable(unary[v])]
  psi=[1.0]*(4*len(aa)*len(bb))
  for a in aa:
   for b in graph[a]:
    tab=edges[min(a,b),max(a,b)]
    if a>b:tab=[tab[0],tab[2],tab[1],tab[3]]
    i,j=aidx[a],bidx[b];psi[4*(i*len(bb)+j):4*(i*len(bb)+j)+4]=cvtable(tab)
  stats['conversion_s']+=time.monotonic()-convstart
  def doubles(xs):return (C.c_double*max(1,len(xs)))(*xs)
  n=len(aa)+len(bb);nums=(C.c_double*n)();exps=(C.c_uint64*n)();z=C.c_double();ez=C.c_uint64();counts=(C.c_uint64*((4 if selected is None else 7)+(8 if scheduled else 0)))()
  p,r,s=doubles(phi),doubles(rho),doubles(psi)
  mask=None if selected is None else (C.c_uint8*n)(*(int(v in selected_set) for v in aa+bb))
  native_deadline=1e30 if deadline is None else deadline;t=time.monotonic()
  args=(len(aa),len(bb),p,r,s,native_deadline,nums,exps,C.byref(z),C.byref(ez),counts)
  if mask is not None:args=args+(mask,)
  if scheduled:args=args+(C.c_uint64(schedule_cap),)
  status=fn(*args)
  stats['execution_s']+=time.monotonic()-t
  for k,value in zip(['configurations','adds','mults','tree_updates'],counts):stats[k]+=int(value)
  if scheduled:
   offset=4 if selected is None else 7
   for i,name in enumerate(INVARIANCE_COUNTERS):stats[name]+=int(counts[offset+i])
   if schedule_record is not None:
    schedule_record['counters']={name:int(counts[offset+i]) for i,name in enumerate(INVARIANCE_COUNTERS)}
    schedule_record['recognition_complete']=counts[offset+7]==1
  schedule_record=None
  stats['elapsed_s']=time.monotonic()-start
  if status==2:raise stream.DeadlineExceeded(stats)
  if status:raise RangeError('native route refused: '+{1:'arithmetic range',3:'floating environment',4:'error exponent cap',5:'allocation failure',6:'native exception',7:'invalid query mask',8:'invariance schedule metadata admission'}.get(status,str(status)),stats)
  if counts[0] != 1<<len(aa):raise AssertionError('incomplete native stream')
  if z.value<=0:raise ValueError('zero mass in a connected component')
  if selected is not None:
   total=int(counts[0]);m,n=len(aa),len(bb)
   full_adds=(m*(total//2) if m else 0)+n*total;full_mults=3*n*total
   recovery_adds,numerator_mults,suffix_mults=map(int,counts[4:7])
   stats['recovery_adds']+=recovery_adds;stats['numerator_mults']+=numerator_mults;stats['suffix_mults']+=suffix_mults
   stats['full_recovery_adds']+=full_adds;stats['full_recovery_mults']+=full_mults
   stats['omitted_recovery_adds']+=full_adds-recovery_adds
   stats['omitted_recovery_mults']+=full_mults-numerator_mults-suffix_mults
  pubstart=time.monotonic();maxdelta=F(0)
  for i,v in enumerate(aa+bb):
   if selected_set is not None and v not in selected_set:continue
   delta=(int(exps[i])+int(ez.value))*U;maxdelta=max(maxdelta,delta)
   if delta>=F(1,2):raise RangeError('roundoff enclosure unavailable',stats)
   ratio=F(nums[i])/F(z.value);lo=max(F(0),(1-delta)*ratio);hi=min(F(1),ratio/(1-delta))
   if not 0<=lo<=hi<=1:raise AssertionError('invalid enclosure')
   if hi-lo>F(1,100):raise RangeError('delivered width target unavailable',stats)
   p1=(lo+hi)/2
   ans[v]=[1-p1,p1];intervals[v]=[(1-hi,1-lo),(lo,hi)]
   if selected is not None:stats['recovered_variables'].append(v)
  stats['publication_s']+=time.monotonic()-pubstart
  certs.append({'conditioned':aa,'independent':bb,'normalizer_float':z.value,
                'normalizer_exponent':int(ez.value),'numerator_exponents':list(exps),
                'max_delta':str(maxdelta),'configurations':int(counts[0])})
  if selected is not None:
   certs[-1]['recovered_variables']=[v for v in aa+bb if v in selected_set]
   certs[-1]['query_projection']='Only numerator recovery is projected; all component mass and source checks retained.'
 stats['elapsed_s']=time.monotonic()-start;stream._check(deadline,stats)
 return {'status':'CERTIFIED_INTERVAL','intervals':intervals,'points':ans,'stats':stats,
         'certificate':{'method':'current-leaf product trees, per-operation error exponents, runtime range guards',
                        'components':certs,'build':provenance,'independent_numeric_replay_performed':False,
                        'clock_contract':'Linux CLOCK_MONOTONIC absolute deadline from Python, checked before/during construction and stream and after completion; wrapper final deadline remains authoritative.',
                        'input_gauge':'Each exact merged unary/pair is divided by its positive maximum; these constants cancel from normalized marginals.',
                        'cost':'Source validation/clearing/graph recognition + exact gauge/conversion checks + O(m*n+(n*log(m+1)+m+n)*2**m) binary64 work per component + exact-rational publication. Dense missing-edge identity slots are charged O(m*n). External parser and separate verifier are caller costs.'}}
