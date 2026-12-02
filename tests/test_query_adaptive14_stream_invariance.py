"""Independent native controls for converted-leaf Gray-update invariance.

The reference below is the literal wave-f kernel, SHA256 pinned independently of
candidate sources. These tests compile both kernels only when explicitly run.
No deadline-selected result is used as an arithmetic accuracy oracle. The
independent exact oracle reads every original factor, including evidence-sliced
and unrequested components; same binary64 leaves do not assert source independence.
"""
from fractions import Fraction as F
from itertools import product
from pathlib import Path
import ctypes as C
import hashlib
import math
import os
import re
import struct
import subprocess
import time

import pytest

from pgm.algorithms.structural import stream_float


FROZEN_SHA256 = 'e2f10447b939c52c36aeb715a0d4239f6598a1307646d9d21df2ab83821ea551'
FROZEN_CPP = r"""#include <cmath>
#include <cstdint>
#include <cfloat>
#include <cfenv>
#include <ctime>
#include <new>
#include <vector>
#include <limits>
#include <algorithm>

// Strict binary64, no reassociation/FMA. Runtime checks reject a changed FP env.
static_assert(DBL_MANT_DIG==53 && std::numeric_limits<double>::is_iec559,
              "binary64 required");
struct V { double x; uint64_t e; };
// HOST CLOCK ADAPTER (11 Nov 2026, shared by both arms): the deadline is an ABSOLUTE value of the SAME clock Python's time.monotonic() reads on this host --
// Linux: CLOCK_MONOTONIC; Apple: CLOCK_UPTIME_RAW (= mach_absolute_time, the implementation of time.monotonic on macOS; pauses during host sleep exactly as Python's clock does).
#if defined(__APPLE__)
#define CEX_DEADLINE_CLOCK CLOCK_UPTIME_RAW
#else
#define CEX_DEADLINE_CLOCK CLOCK_MONOTONIC
#endif
static double now_mono(){ timespec ts; if(clock_gettime(CEX_DEADLINE_CLOCK,&ts)) return std::numeric_limits<double>::infinity(); return double(ts.tv_sec)+1e-9*ts.tv_nsec; }
struct Kernel {
 uint64_t adds=0,muls=0,updates=0,configs=0; int status=0; double deadline=0;
 void poll(){ if(now_mono()>=deadline)status=2; if(std::fegetround()!=FE_TONEAREST)status=3; }
 V add(V a,V b) {
  volatile double z=a.x+b.x; ++adds;
  if (!std::isfinite(z) || (z>0 && (z<2*DBL_MIN || z>DBL_MAX/2))) status=1;
  uint64_t e=std::max(a.e,b.e)+1; if(e >= (uint64_t(1)<<52)) status=4;
  return {z,e};
 }
 V mul(V a,V b) {
  volatile double z=a.x*b.x; ++muls;
  if (!std::isfinite(z) || (a.x>0 && b.x>0 && (z<2*DBL_MIN || z>DBL_MAX/2))) status=1;
  uint64_t e=a.e+b.e+1; if(e >= (uint64_t(1)<<52)) status=4;
  return {z,e};
 }
};
struct Tree {
 size_t base; std::vector<V> t; Kernel* k;
 Tree(const std::vector<double>& x, Kernel* kk):k(kk) {
  k->poll();
  base=1;while(base<x.size())base*=2;
  t.assign(2*base,{1.0,0});
  for(size_t i=0;i<x.size();++i)t[base+i]={x[i],1};
  for(size_t i=base-1;i>0;--i){t[i]=k->mul(t[2*i],t[2*i+1]);if((i&1023)==0)k->poll();}
  k->poll();
 }
 void set(size_t i,double x) {
  i+=base;t[i]={x,1};
  while(i>1){i/=2;t[i]=k->mul(t[2*i],t[2*i+1]);}
  ++k->updates;
 }
 V root()const{return t[1];}
};
// The legacy specialization retains its arithmetic and four-counter ABI.  A
// query mask only projects numerator recovery; every configuration still
// contributes to the full component normalizer and its rounding certificate.
template<bool Projected>
static int stream_run_impl(int m,int n,const double* phi,const double* rho,
 const double* psi,double deadline_abs,double* nums,uint64_t* exps,double* zout,
 uint64_t* ezout,uint64_t* counts,const uint8_t* selected) {
 try {
 Kernel k; k.deadline=deadline_abs; k.poll(); if(k.status)return k.status;
 if(std::fegetround()!=FE_TONEAREST || m<0 || n<0 || m>=63) return 3;
 uint64_t recovery_adds=0,numerator_muls=0,suffix_muls=0;
 uint64_t selected_a=0;
 int first_b=0;
 if constexpr(Projected){
  if(!selected)return 7;
  first_b=n;
  for(int i=0;i<m+n;++i){
   if((i&1023)==0){k.poll();if(k.status)return k.status;}
   if(selected[i]>1)return 7;
   if(i<m && selected[i])selected_a|=uint64_t(1)<<i;
   if(i>=m && selected[i] && first_b==n)first_b=i-m;
  }
 }
 // Linux CPython time.monotonic and this CLOCK_MONOTONIC share one epoch/suspend policy.
 std::vector<double> leaves(std::max(1,m),1.0);
 for(int i=0;i<m;++i)leaves[i]=phi[2*i];
 Tree ut(leaves,&k);
 std::vector<Tree> qt;qt.reserve(2*n);
 for(int j=0;j<n && !k.status;++j)for(int b=0;b<2 && !k.status;++b){
  std::vector<double> x(m+1,1.0);x[0]=rho[2*j+b];
  for(int i=0;i<m;++i)x[i+1]=psi[4*(i*n+j)+b];
  qt.emplace_back(x,&k); k.poll();
 }
 V Z={0,0};std::vector<V> N(m+n,{0,0}),ss(n),pre(n+1);
 const uint64_t total=uint64_t(1)<<m;
 for(uint64_t step=0;step<total;++step){
  if((step&1023)==0){
   k.poll(); if(k.status)break;
  }
  if(k.status)break;
  uint64_t gray=step^(step>>1);
  if(step){
   int i=__builtin_ctzll(step);int a=(gray>>i)&1;
   ut.set(i,phi[2*i+a]);
   for(int j=0;j<n;++j){for(int b=0;b<2;++b)
    qt[2*j+b].set(i+1,psi[4*(i*n+j)+2*a+b]);
    if((j&1023)==0)k.poll();
   }
  }
  for(int j=0;j<n;++j)ss[j]=k.add(qt[2*j].root(),qt[2*j+1].root());
  pre[0]=ut.root();for(int j=0;j<n;++j)pre[j+1]=k.mul(pre[j],ss[j]);
  V W=pre[n];Z=k.add(Z,W);
  if constexpr(Projected){
   // Compile demand once, then visit only requested state-one numerators.
   // Set-bit order is the same ascending index order as the legacy loop;
   // every retained addition and all global mass work stay unchanged.
   uint64_t pending=gray&selected_a;
   while(pending){
    int i=__builtin_ctzll(pending);pending&=pending-1;
    ++recovery_adds;N[i]=k.add(N[i],W);
   }
  }else{
   for(int i=0;i<m;++i)if((gray>>i)&1)N[i]=k.add(N[i],W);
  }
  V suffix={1,0};
  for(int j=n-1;j>=first_b;--j){
   if(!Projected || selected[m+j]){
    V term=k.mul(k.mul(pre[j],qt[2*j+1].root()),suffix);
    N[m+j]=k.add(N[m+j],term);
    if constexpr(Projected){++recovery_adds;numerator_muls+=2;}
   }
   // The suffix at first_b is never consumed by projected recovery.  All
   // products that ARE consumed retain the legacy right-to-left order.
   if(!Projected || j>first_b){
    suffix=k.mul(suffix,ss[j]);
    if constexpr(Projected)++suffix_muls;
   }
  }
  ++k.configs;
 }
 k.poll();
 counts[0]=k.configs;counts[1]=k.adds;counts[2]=k.muls;counts[3]=k.updates;
 if constexpr(Projected){counts[4]=recovery_adds;counts[5]=numerator_muls;counts[6]=suffix_muls;}
 *zout=Z.x;*ezout=Z.e;
 for(int i=0;i<m+n;++i){nums[i]=N[i].x;exps[i]=N[i].e;}
 return k.status;
 }catch(const std::bad_alloc&){return 5;}catch(...){return 6;}
}

extern "C" int stream_run(int m,int n,const double* phi,const double* rho,
 const double* psi,double deadline_abs,double* nums,uint64_t* exps,double* zout,
 uint64_t* ezout,uint64_t* counts) {
 return stream_run_impl<false>(m,n,phi,rho,psi,deadline_abs,nums,exps,zout,ezout,counts,nullptr);
}

extern "C" int stream_run_query(int m,int n,const double* phi,const double* rho,
 const double* psi,double deadline_abs,double* nums,uint64_t* exps,double* zout,
 uint64_t* ezout,uint64_t* counts,const uint8_t* selected) {
 return stream_run_impl<true>(m,n,phi,rho,psi,deadline_abs,nums,exps,zout,ezout,counts,selected);
}
"""

# Only the test clock is replaceable. The ordinary frozen/candidate libraries
# retain the real host clock; neither their arithmetic nor their poll sites move.
ROUNDING_SHIM = r'''
extern "C" int test_get_rounding(){return std::fegetround();}
extern "C" int test_set_rounding(int mode){return std::fesetround(mode);}
extern "C" int test_upward(){return FE_UPWARD;}
'''
CLOCK_SHIM = r'''
static uint64_t test_clock_calls=0,test_clock_stop=1;
static double now_mono(){return ++test_clock_calls>=test_clock_stop ? 2.0 : 0.0;}
extern "C" void test_stop_clock(uint64_t stop){test_clock_calls=0;test_clock_stop=stop;}
'''
DELEGATION_SHIM = r'''
static uint64_t test_legacy_entries=0,test_legacy_entry_clock=0;
static double test_legacy_deadline=0;
static bool test_fail_tree_reserve=false,test_reports_failure_counts=false;
extern "C" void test_reset_delegation(){
 test_legacy_entries=0;test_legacy_entry_clock=0;test_legacy_deadline=0;
 test_fail_tree_reserve=false;test_reports_failure_counts=false;
}
extern "C" uint64_t test_delegation_entries(){return test_legacy_entries;}
extern "C" uint64_t test_delegation_entry_clock(){return test_legacy_entry_clock;}
extern "C" double test_delegation_deadline(){return test_legacy_deadline;}
extern "C" int test_delegation_reports_failures(){return test_reports_failure_counts;}
extern "C" void test_fail_next_tree_reserve(){test_fail_tree_reserve=true;}
'''
SCHEDULE_FIELDS = ('comparisons','invariant','varying','omitted_updates',
                   'omitted_mults','dense_flips','sparse_flips','complete')


def _configure(lib, optimized):
    dp=C.POINTER(C.c_double);up=C.POINTER(C.c_uint64)
    signature=[C.c_int,C.c_int,dp,dp,dp,C.c_double,dp,up,dp,up,up]
    for name,extra in [('stream_run',[]),('stream_run_query',[C.POINTER(C.c_uint8)])]:
        fn=getattr(lib,name);fn.argtypes=signature+extra;fn.restype=C.c_int
        if optimized:
            fn=getattr(lib,name+'_invariant')
            fn.argtypes=signature+extra+[C.c_uint64];fn.restype=C.c_int
    lib.test_get_rounding.argtypes=[];lib.test_get_rounding.restype=C.c_int
    lib.test_set_rounding.argtypes=[C.c_int];lib.test_set_rounding.restype=C.c_int
    lib.test_upward.argtypes=[];lib.test_upward.restype=C.c_int
    return lib


@pytest.fixture(scope='module')
def native_pair(tmp_path_factory):
    assert hashlib.sha256(FROZEN_CPP.encode()).hexdigest()==FROZEN_SHA256
    folder=tmp_path_factory.mktemp('stream-invariance-native')
    candidate=(stream_float.BASE/'stream_kernel.cpp').read_text()
    clocked,changes=re.subn(r'static double now_mono\(\)\{[^\n]*\}',CLOCK_SHIM,candidate,count=1)
    assert changes==1, 'controlled-clock fixture must replace exactly the clock adapter'
    observed=clocked.replace('struct Kernel {',DELEGATION_SHIM+'\nstruct Kernel {',1)
    entry='uint64_t* ezout,uint64_t* counts,const uint8_t* selected) {\n Kernel k;'
    assert observed.count(entry)==1
    observed=observed.replace(entry,'''uint64_t* ezout,uint64_t* counts,const uint8_t* selected) {
 ++test_legacy_entries;test_legacy_entry_clock=test_clock_calls;
 test_legacy_deadline=deadline_abs;test_reports_failure_counts=ReportFailureCounts;
 Kernel k;''',1)
    reserve='FixedForest qt(m,n,rho,psi,&k);'
    # The dense executor now owns one transposed forest allocation. Inject at
    # its actual allocation boundary; the independent frozen source is intact.
    assert observed.count(reserve)==1
    observed=observed.replace(reserve,'''if(test_fail_tree_reserve){test_fail_tree_reserve=false;throw std::bad_alloc();}
 FixedForest qt(m,n,rho,psi,&k);''',1)
    libraries={}
    for label,source in [('legacy',FROZEN_CPP),('candidate',candidate),('clocked',clocked),('observed',observed)]:
        cpp=folder/(label+'.cpp');binary=folder/(label+'.so')
        cpp.write_text(source+'\n'+ROUNDING_SHIM)
        # Keep these explicit: a candidate flag change cannot silently weaken
        # the independent frozen native comparison.
        flags=['-O3','-std=c++17','-shared','-fPIC','-fno-fast-math',
               '-ffp-contract=off','-frounding-math']
        assert stream_float.FLAGS==flags
        result=subprocess.run([os.environ.get('CXX','g++'),*flags,str(cpp),'-o',str(binary)],
                              capture_output=True,text=True,timeout=60)
        assert result.returncode==0,result.stderr
        libraries[label]=_configure(C.CDLL(str(binary)),label!='legacy')
    for label in ('clocked','observed'):
        libraries[label].test_stop_clock.argtypes=[C.c_uint64]
        libraries[label].test_stop_clock.restype=None
    observed_lib=libraries['observed']
    for name,result in [('test_reset_delegation',None),('test_delegation_entries',C.c_uint64),
                        ('test_delegation_entry_clock',C.c_uint64),('test_delegation_deadline',C.c_double),
                        ('test_delegation_reports_failures',C.c_int),('test_fail_next_tree_reserve',None)]:
        fn=getattr(observed_lib,name);fn.argtypes=[];fn.restype=result
    return libraries


def bits(x):
    return struct.pack('=d',x)


def raw_values(m,n,kind='dense'):
    phi=[x for _ in range(m) for x in (F(3,4),F(1))]
    rho=[x for _ in range(n) for x in (F(1,2),F(1))]
    psi=[x for _ in range(m*n) for x in (F(1,2),F(5,8),F(3,4),F(1))]
    if kind=='sparse':
        for i in range(m):
            if i%2==0:phi[2*i:2*i+2]=[F(3,4)]*2
            for j in range(n):
                offset=4*(i*n+j)
                if (i+j)%3:psi[offset:offset+4]=[F(1)]*4
                else:psi[offset:offset+4]=[F(1,2),F(5,8),F(1,2),F(1)]
    elif kind=='unary_only':
        phi=[F(3,4)]*(2*m)
    elif kind=='zeros':
        assert m and n
        phi[:2]=[F(1)]*2
        psi[:4]=[F(0),F(1,2),F(0),F(1)]
    elif kind=='signed_zero':
        assert m and n
        phi[:2]=[0.0,-0.0]
        psi[:4]=[0.0,F(1,2),-0.0,F(1,2)]
    elif kind=='constant':
        phi=[F(3,4)]*(2*m);psi=[F(1,2)]*(4*m*n)
    elif kind!='dense':raise ValueError(kind)
    return phi,rho,psi


def _guarded(ctype,size,initial):
    storage=(ctype*(size+2))(*([initial]*(size+2)))
    pointer=C.cast(C.byref(storage,C.sizeof(ctype)),C.POINTER(ctype))
    return storage,pointer


def native_call(lib,m,n,values,mask=None,*,invariant=False,cap=None,
                deadline=None,null_mask=False):
    arrays=[(C.c_double*max(1,len(row)))(*map(float,row)) for row in values]
    source_bytes=[bytes(row) for row in arrays]
    projected=mask is not None or null_mask
    length=(7 if projected else 4)+(8 if invariant else 0)
    ns,np=_guarded(C.c_double,max(1,m+n),7.25)
    es,ep=_guarded(C.c_uint64,max(1,m+n),123)
    cs,cp=_guarded(C.c_uint64,length,123)
    zs,zp=_guarded(C.c_double,1,7.25);ezs,ezp=_guarded(C.c_uint64,1,123)
    args=[m,n,*arrays,time.monotonic()+30 if deadline is None else deadline,np,ep,zp,ezp,cp]
    if projected:
        selected=None if null_mask else (C.c_uint8*max(1,len(mask)))(*mask)
        args.append(selected)
    if invariant:args.append((1<<63) if cap is None else cap)
    name='stream_run'+('_query' if projected else '')+('_invariant' if invariant else '')
    status=getattr(lib,name)(*args)
    assert [bytes(row) for row in arrays]==source_bytes
    for storage,guard in [(ns,7.25),(es,123),(cs,123),(zs,7.25),(ezs,123)]:
        assert storage[0]==storage[-1]==guard, 'native ABI wrote outside its declared output'
    counts=list(cs)[1:-1]
    return dict(status=status,z=zs[1],ez=ezs[1],nums=list(ns)[1:1+m+n],
                exps=list(es)[1:1+m+n],counts=counts[:7 if projected else 4],
                schedule=dict(zip(SCHEDULE_FIELDS,counts[7 if projected else 4:])))


def independent_schedule(m,n,values,flips=None):
    phi,_,psi=values
    unary_depth=(max(1,m)-1).bit_length();pair_depth=m.bit_length()
    invariant=0;omitted_updates=0;omitted_mults=0;dense=0;sparse=0
    multiplicity=[1<<(m-i-1) for i in range(m)] if flips is None else [
        sum((step & -step).bit_length()-1==i for step in range(1,flips+1)) for i in range(m)]
    for i in range(m):
        same_unary=bits(float(phi[2*i]))==bits(float(phi[2*i+1]))
        same_pairs=sum(bits(float(psi[4*(i*n+j)+b]))==bits(float(psi[4*(i*n+j)+2+b]))
                       for j in range(n) for b in (0,1))
        invariant+=same_unary+same_pairs
        omitted_updates+=multiplicity[i]*(same_unary+same_pairs)
        omitted_mults+=multiplicity[i]*(same_unary*unary_depth+same_pairs*pair_depth)
        if same_pairs==0:dense+=multiplicity[i]
        else:sparse+=multiplicity[i]
    comparisons=m*(2*n+1)
    return dict(comparisons=comparisons,invariant=invariant,varying=comparisons-invariant,
                omitted_updates=omitted_updates,omitted_mults=omitted_mults,
                dense_flips=dense,sparse_flips=sparse,complete=1)


def exact_raw(m,n,values):
    phi,rho,psi=[[F(x) for x in row] for row in values]
    z=F(0);numerators=[F(0)]*(m+n)
    for states in product((0,1),repeat=m+n):
        weight=math.prod(phi[2*i+states[i]] for i in range(m))
        weight*=math.prod(rho[2*j+states[m+j]] for j in range(n))
        weight*=math.prod(psi[4*(i*n+j)+2*states[i]+states[m+j]] for i in range(m) for j in range(n))
        z+=weight
        for v,state in enumerate(states):
            if state:numerators[v]+=weight
    return z,numerators


def assert_same_arithmetic(left,right):
    assert left['status']==right['status']==0
    assert bits(left['z'])==bits(right['z']) and left['ez']==right['ez']
    assert [bits(x) for x in left['nums']]==[bits(x) for x in right['nums']]
    assert left['exps']==right['exps']
    assert left['counts'][0:2]==right['counts'][0:2]
    assert left['counts'][4:]==right['counts'][4:]


@pytest.mark.parametrize('kind',['dense','sparse','unary_only','zeros','signed_zero','constant'])
@pytest.mark.parametrize('selected',[None,(),(0,),(3,),(4,),(0,2,4,6),tuple(range(7))])
def test_frozen_native_bits_exponents_masks_and_actual_work(native_pair,kind,selected):
    m,n=3,4;values=raw_values(m,n,kind)
    mask=None if selected is None else [int(v in selected) for v in range(m+n)]
    legacy=native_call(native_pair['legacy'],m,n,values,mask)
    old_abi=native_call(native_pair['candidate'],m,n,values,mask)
    result=native_call(native_pair['candidate'],m,n,values,mask,invariant=True)
    assert old_abi==legacy, 'the original four/seven-counter entrypoints remain frozen'
    assert_same_arithmetic(legacy,result)
    expected=independent_schedule(m,n,values)
    assert result['schedule']==expected
    assert legacy['counts'][2]-result['counts'][2]==expected['omitted_mults']
    assert legacy['counts'][3]-result['counts'][3]==expected['omitted_updates']
    if kind=='dense':
        assert expected['invariant']==expected['omitted_updates']==expected['omitted_mults']==0
        assert result['counts']==legacy['counts']
    if kind=='unary_only':
        assert expected['sparse_flips']==0 and expected['dense_flips']==(1<<m)-1
    exact_z,nums=exact_raw(m,n,values);unit=F(1,1<<53)
    assert (1-unit)**result['ez']*exact_z<=F(result['z'])<=(1+unit)**result['ez']*exact_z
    for v in range(m+n):
        if selected is not None and v not in selected:
            assert bits(result['nums'][v])==bits(0.0) and result['exps'][v]==0
        else:
            exponent=result['exps'][v]
            assert (1-unit)**exponent*nums[v]<=F(result['nums'][v])<=(1+unit)**exponent*nums[v]


@pytest.mark.parametrize('m,n',[(0,0),(0,3),(1,0),(1,2),(4,0),(4,3)])
@pytest.mark.parametrize('selected',['all','empty'])
def test_zero_gray_dimensions_and_unary_depth_are_priced_separately(native_pair,m,n,selected):
    values=raw_values(m,n,'constant');mask=None if selected=='all' else [0]*(m+n)
    legacy=native_call(native_pair['legacy'],m,n,values,mask)
    result=native_call(native_pair['candidate'],m,n,values,mask,invariant=True)
    assert_same_arithmetic(legacy,result)
    assert result['schedule']==independent_schedule(m,n,values)
    assert legacy['counts'][2]-result['counts'][2]==result['schedule']['omitted_mults']
    assert legacy['counts'][3]-result['counts'][3]==result['schedule']['omitted_updates']
    if (m,n)==(1,0):
        assert result['schedule']['omitted_updates']==1
        assert result['schedule']['omitted_mults']==0


def test_signed_zero_is_bit_distinct_even_when_python_equality_says_equal(native_pair):
    values=raw_values(1,1,'signed_zero')
    assert values[0][0]==values[0][1] and bits(values[0][0])!=bits(values[0][1])
    result=native_call(native_pair['candidate'],1,1,values,invariant=True)
    assert result['schedule']['invariant']==1  # only the fixed b=1 pair leaf
    assert result['schedule']['varying']==2
    assert result['schedule']['omitted_updates']==1


@pytest.mark.parametrize('projected',[False,True])
def test_metadata_cap_is_admitted_before_optional_schedule(native_pair,projected):
    m,n=3,4;values=raw_values(m,n,'sparse');mask=[1]*7 if projected else None
    cap=4096+16*(m+1)+8*m*n
    assert stream_float._invariance_metadata_bound(m,n)==cap
    refused=native_call(native_pair['candidate'],m,n,values,mask,invariant=True,cap=cap-1)
    assert refused['status']==8
    assert refused['z']==7.25 and refused['ez']==123
    assert refused['nums']==[7.25]*7 and refused['exps']==[123]*7
    admitted=native_call(native_pair['candidate'],m,n,values,mask,invariant=True,cap=cap)
    assert admitted['status']==0 and admitted['schedule']['complete']==1


@pytest.mark.parametrize('projected',[False,True])
def test_expired_environment_range_and_mask_refusals_remain_typed(native_pair,projected):
    lib=native_pair['candidate'];values=raw_values(3,4,'sparse');mask=[1]*7 if projected else None
    assert native_call(lib,3,4,values,mask,invariant=True,deadline=0)['status']==2
    assert native_call(lib,63,0,([],[],[]),[0]*63 if projected else None,invariant=True)['status']==3
    if projected:
        assert native_call(lib,3,4,values,[0,0,0,0,0,0,2],invariant=True)['status']==7
        assert native_call(lib,3,4,values,invariant=True,null_mask=True)['status']==7
    # Both inputs are nonzero finite; multiplying them must trigger range refusal.
    underflow=([1e-200]*4,[],[])
    assert native_call(lib,2,0,underflow,[1,1] if projected else None,invariant=True)['status']==1
    saved=lib.test_get_rounding()
    try:
        assert lib.test_set_rounding(lib.test_upward())==0
        refused=native_call(lib,3,4,values,mask,invariant=True,deadline=1e30)
    finally:
        assert lib.test_set_rounding(saved)==0
    assert refused['status']==3


def test_stopped_native_prefix_reports_actual_not_planned_savings(native_pair):
    lib=native_pair['clocked'];m,n=6,3;values=raw_values(m,n,'sparse')
    total=1<<m;seen_partial=False;seen_complete=False;seen_recognition_prefix=False
    for stop in (1,2,4,8,12,16,24,32,48,64,96,128,256):
        lib.test_stop_clock(stop)
        result=native_call(lib,m,n,values,[1]*(m+n),invariant=True,deadline=1.0)
        assert result['status'] in (0,2)
        schedule=result['schedule']
        assert schedule['complete'] in (0,1)
        assert schedule['comparisons']==schedule['invariant']+schedule['varying']
        assert 0<=schedule['comparisons']<=m*(2*n+1)
        # Recognition has an explicit completion flag; no partial schedule may
        # be promoted to one with all source leaves checked.
        if schedule['complete']!=1:
            seen_recognition_prefix|=0<schedule['comparisons']<m*(2*n+1)
            assert result['counts'][0]==0
            assert all(schedule[key]==0 for key in ('omitted_updates','omitted_mults','dense_flips','sparse_flips'))
            continue
        c=result['counts'][0]
        assert 0<=c<=total
        lower=independent_schedule(m,n,values,flips=max(0,c-1))
        upper=independent_schedule(m,n,values,flips=min(total-1,c))
        for key in ('omitted_updates','omitted_mults'):
            assert lower[key]<=schedule[key]<=upper[key]
        if result['status']==0:
            seen_complete=True
            assert schedule==independent_schedule(m,n,values)
        elif 0<c<total:
            seen_partial=True
            assert schedule['omitted_updates']<independent_schedule(m,n,values)['omitted_updates']
    assert seen_recognition_prefix and seen_partial and seen_complete


@pytest.mark.parametrize('m,n',[(0,0),(0,3),(1,0),(3,4)])
@pytest.mark.parametrize('selection',['all','empty','mixed'])
def test_zero_invariance_delegates_once_with_legacy_bits_and_actual_work(native_pair,m,n,selection):
    values=raw_values(m,n,'dense')
    mask=None if selection=='all' else [int(selection=='mixed' and i%2==0) for i in range(m+n)]
    legacy=native_call(native_pair['legacy'],m,n,values,mask)
    lib=native_pair['observed'];lib.test_reset_delegation();lib.test_stop_clock(1<<60)
    result=native_call(lib,m,n,values,mask,invariant=True,deadline=1.0)
    assert lib.test_delegation_entries()==1
    assert lib.test_delegation_reports_failures()==1
    assert lib.test_delegation_deadline()==1.0
    assert_same_arithmetic(legacy,result)
    assert result['counts']==legacy['counts']
    assert result['schedule']==independent_schedule(m,n,values)
    assert result['schedule']['invariant']==result['schedule']['omitted_updates']==0


@pytest.mark.parametrize('kind',['sparse','unary_only','constant'])
@pytest.mark.parametrize('projected',[False,True])
def test_real_invariance_retains_scheduler_without_legacy_delegation(native_pair,kind,projected):
    m,n=3,4;values=raw_values(m,n,kind);mask=[1,0,0,1,0,0,1] if projected else None
    lib=native_pair['observed'];lib.test_reset_delegation();lib.test_stop_clock(1<<60)
    result=native_call(lib,m,n,values,mask,invariant=True,deadline=1.0)
    expected=independent_schedule(m,n,values)
    assert expected['invariant']>0 and expected['omitted_updates']>0
    assert lib.test_delegation_entries()==0
    assert result['status']==0 and result['schedule']==expected
    legacy=native_call(native_pair['legacy'],m,n,values,mask)
    assert_same_arithmetic(legacy,result)
    assert legacy['counts'][2]-result['counts'][2]==expected['omitted_mults']
    assert legacy['counts'][3]-result['counts'][3]==expected['omitted_updates']


@pytest.mark.parametrize('projected',[False,True])
def test_dense_delegation_deadline_prefix_keeps_clock_and_truthful_counters(native_pair,projected):
    lib=native_pair['observed'];m,n=6,3;values=raw_values(m,n,'dense')
    mask=[1,0,0,0,0,0,0,0,1] if projected else None
    # Exact poll indices for this fixed geometry: outer entry, optional mask,
    # two per recognized axis, recognition exit; delegated entry/mask, two
    # unary-tree polls, two fixed-forest polls, then initial configuration poll.
    # The same per-transition poll and failure-count obligations remain.
    recognized=2+int(projected)+2*m
    first_config=recognized+1+int(projected)+2+2+1
    completed=first_config+(1<<m)
    cases=[(4,0,False),(recognized,0,False),(recognized+1,0,True),
           (first_config,0,True),(first_config+1,2,True),
           (first_config+7,8,True),(completed,1<<m,True),(completed+1,1<<m,True)]
    for stop,configs,recognition_complete in cases:
        lib.test_reset_delegation();lib.test_stop_clock(stop)
        result=native_call(lib,m,n,values,mask,invariant=True,deadline=1.0)
        schedule=result['schedule'];counts=result['counts']
        assert result['status']==(0 if stop==completed+1 else 2)
        assert counts[0]==configs
        assert schedule['complete']==int(recognition_complete)
        assert schedule['comparisons']==schedule['varying']
        assert schedule['invariant']==schedule['omitted_updates']==schedule['omitted_mults']==0
        assert schedule['dense_flips']==max(configs-1,0) and schedule['sparse_flips']==0
        assert lib.test_delegation_entries()==int(recognition_complete)
        if not recognition_complete:
            assert counts==[0]*len(counts)
            assert 0<schedule['comparisons']<=m*(2*n+1)
            continue
        assert schedule['comparisons']==m*(2*n+1)
        assert lib.test_delegation_entry_clock()==recognized
        assert lib.test_delegation_deadline()==1.0
        assert lib.test_delegation_reports_failures()==1
        if stop==recognized+1:
            assert counts==[0]*len(counts)
            assert result['z']==7.25 and result['nums']==[7.25]*(m+n)
        elif stop==first_config:
            # Both tree kinds have eight leaves; setup completed 7*(1+6)
            # multiplies but no configuration, transition or numerator work.
            assert counts==[0,0,49,0]+([0,0,0] if projected else [])
        else:
            # Remove only the recognizer's known poll prefix. The old exported
            # executor then stops at the identical arithmetic boundary.
            lib.test_reset_delegation();lib.test_stop_clock(stop-recognized)
            reference=native_call(lib,m,n,values,mask,deadline=1.0)
            assert result['status']==reference['status']
            assert counts==reference['counts']
            assert bits(result['z'])==bits(reference['z']) and result['ez']==reference['ez']
            assert list(map(bits,result['nums']))==list(map(bits,reference['nums']))
            assert result['exps']==reference['exps']


@pytest.mark.parametrize('projected',[False,True])
def test_delegated_setup_allocation_failure_keeps_work_and_legacy_failure_abi(native_pair,projected):
    lib=native_pair['observed'];m,n=3,4;values=raw_values(m,n,'dense')
    mask=[1,0,0,1,0,0,1] if projected else None
    for invariant in (False,True):
        lib.test_reset_delegation();lib.test_stop_clock(1<<60);lib.test_fail_next_tree_reserve()
        result=native_call(lib,m,n,values,mask,invariant=invariant,deadline=1.0)
        assert result['status']==5 and lib.test_delegation_entries()==1
        assert lib.test_delegation_reports_failures()==int(invariant)
        assert result['z']==7.25 and result['ez']==123
        assert result['nums']==[7.25]*(m+n) and result['exps']==[123]*(m+n)
        if invariant:
            # Unary tree setup really multiplied three internal nodes before
            # the injected pair-tree reserve failure. Do not report zero work.
            assert result['counts']==[0,0,3,0]+([0,0,0] if projected else [])
            assert result['schedule']==independent_schedule(m,n,values,flips=0)
        else:
            assert result['counts']==[123]*(7 if projected else 4)
    for invariant in (False,True):
        lib.test_reset_delegation();lib.test_stop_clock(1)
        result=native_call(lib,m,n,values,mask,invariant=invariant,deadline=1.0)
        assert result['status']==2
        assert result['counts']==([0] if invariant else [123])*(7 if projected else 4)


def public_source(variant='positive'):
    # A connected sparse bipartite path, with factor axes deliberately reversed.
    # Two distinct exact entries round to the same binary64 value after gauge.
    rounded=F(1,2)+F(1,1<<56)
    edges=((0,3),(0,4),(1,4),(1,5),(2,5),(2,6))
    factors=[dict(scope=(b,a),values=[F(1,2),rounded,F(3,4),F(1)]) for a,b in edges]
    factors.extend([dict(scope=(0,),values=[F(1),F(1)-F(1,1<<55)]),
                    dict(scope=(2,),values=[3,3])])
    model=dict(cards=[2]*7,evidence={},factors=factors)
    if variant=='evidence':model['evidence']={6:1}
    elif variant=='zeros':factors[0]['values']=[0,0,F(3,4),F(1)]
    elif variant=='disconnected':
        model['cards'].extend([2,2])
        factors.append(dict(scope=(8,7),values=[1,2,3,5]))
    elif variant!='positive':raise ValueError(variant)
    return model


def exact_model(model):
    z=F(0);rows=[[F(0)]*card for card in model['cards']]
    for states in product(*(range(card) for card in model['cards'])):
        if any(states[v]!=s for v,s in model.get('evidence',{}).items()):continue
        weight=F(1)
        for factor in model['factors']:
            index=0
            for v in factor['scope']:index=index*model['cards'][v]+states[v]
            weight*=factor['values'][index]
        z+=weight
        for v,s in enumerate(states):rows[v][s]+=weight
    return z,rows


@pytest.fixture
def bound_public_native(native_pair,monkeypatch):
    # Bind every public call in this module to the actual candidate binary built
    # above; no public test silently compiles or loads another mutable .so.
    provenance=dict(source_sha256=hashlib.sha256((stream_float.BASE/'stream_kernel.cpp').read_bytes()).hexdigest(),
                    binary_sha256='test-local-real-candidate',compiler_flags=list(stream_float.FLAGS))
    monkeypatch.setattr(stream_float,'build',lambda deadline=None:dict(provenance))
    monkeypatch.setattr(stream_float,'_load_verified',lambda record,deadline=None:native_pair['candidate'])
    return native_pair['candidate']


@pytest.mark.parametrize('variant',['positive','evidence','zeros','disconnected'])
@pytest.mark.parametrize('selection',['all','single','subset','empty'])
def test_public_source_oracle_axes_evidence_and_all_components(bound_public_native,variant,selection):
    model=public_source(variant);original=repr(model)
    queries={'all':None,'single':(0,),'subset':(2,6),'empty':()}[selection]
    legacy=stream_float.solve(model,query_variables=queries,deadline=time.monotonic()+30,invariant_updates=False)
    result=stream_float.solve(model,query_variables=queries,deadline=time.monotonic()+30,invariant_updates=True)
    assert repr(model)==original
    assert result['intervals']==legacy['intervals'] and result['points']==legacy['points']
    assert result['certificate']['components']==legacy['certificate']['components']
    for key in ('source_entries_validated','source_conversions_checked','sliced_entries',
                'configurations','adds'):
        assert result['stats'][key]==legacy['stats'][key]
    assert result['stats']['source_entries_validated']==sum(len(f['values']) for f in model['factors'])
    z,rows=exact_model(model);assert z>0
    for v,row in enumerate(result['intervals']):
        if queries is not None and v not in queries:assert row is None
        else:
            for s,(lo,hi) in enumerate(row):assert lo<=rows[v][s]/z<=hi
    assert result['stats']['tree_updates']<legacy['stats']['tree_updates']
    assert result['stats']['mults']<legacy['stats']['mults']


def test_exact_distinct_source_entries_are_both_validated_before_converted_invariance(bound_public_native,monkeypatch):
    model=public_source();seen=[];convert=stream_float._convert
    def recording(q):
        seen.append(q)
        return convert(q)
    monkeypatch.setattr(stream_float,'_convert',recording)
    result=stream_float.solve(model,deadline=time.monotonic()+30)
    low=F(1,2);high=low+F(1,1<<56)
    assert low!=high and bits(float(low))==bits(float(high))
    assert low in seen and high in seen
    assert result['stats']['source_conversions_checked']==len(seen)
    assert result['stats']['source_entries_validated']==28
    z,rows=exact_model(model)
    assert rows[0][0]!=rows[0][1], 'the exact source has not been replaced by an independence model'
    for v,intervals in enumerate(result['intervals']):
        for s,(lo,hi) in enumerate(intervals):assert lo<=rows[v][s]/z<=hi


@pytest.mark.parametrize('flag',[None,0,1,'yes',(),[]])
def test_invariance_option_accepts_only_a_boolean(bound_public_native,flag):
    with pytest.raises((TypeError,ValueError),match='[Bb]ool'):
        stream_float.solve(public_source(),invariant_updates=flag)


@pytest.mark.parametrize('enabled',[False,True])
@pytest.mark.parametrize('kind',['negative_unselected_source','bad_length','conversion_underflow','zero_mass'])
def test_optional_schedule_cannot_bypass_source_conversion_or_mass_checks(bound_public_native,enabled,kind):
    model=public_source('evidence')
    if kind=='negative_unselected_source':
        # This entry is excluded by evidence, but source validity still owns it.
        model['factors'][-3]['values'][0]=-1
        exception=ValueError;match='nonnegative exact'
    elif kind=='bad_length':
        model['factors'][0]['values'].pop();exception=ValueError;match='length'
    elif kind=='conversion_underflow':
        model['factors'].append(dict(scope=(0,),values=[F(1,1<<2000),F(1)]))
        exception=stream_float.RangeError;match='conversion range'
    else:
        model['cards'].extend([2,2])
        model['factors'].extend([dict(scope=(7,),values=[1,0]),dict(scope=(8,),values=[1,0]),
                                 dict(scope=(8,7),values=[0,1,1,0])])
        assert exact_model(model)[0]==0
        exception=ValueError;match='zero mass'
    with pytest.raises(exception,match=match):
        stream_float.solve(model,query_variables=(0,),deadline=time.monotonic()+30,invariant_updates=enabled)


def test_optional_metadata_memory_refusal_preserves_admitted_legacy_route(bound_public_native,monkeypatch):
    model=public_source()
    legacy=stream_float.solve(model,invariant_updates=False,deadline=time.monotonic()+30)
    base=legacy['stats']['native_allocation_bound_bytes']
    schedule=4096+16*(3+1)+8*3*4
    assert stream_float._invariance_metadata_bound(3,4)==schedule
    monkeypatch.setattr(stream_float,'NATIVE_MEMORY_LIMIT',base+schedule-1)
    fallback=stream_float.solve(model,invariant_updates=True,deadline=time.monotonic()+30)
    assert fallback['intervals']==legacy['intervals']
    assert fallback['certificate']['components']==legacy['certificate']['components']
    for key in ('adds','mults','tree_updates','configurations'):
        assert fallback['stats'][key]==legacy['stats'][key]
    record,=fallback['stats']['leaf_invariance']['components']
    assert record['status']=='LOCAL_MEMORY' and record['counters'] is None
    assert record['metadata_bound_bytes']==schedule
    assert record['available_metadata_bytes']==schedule-1
    assert record['base_native_allocation_bound_bytes']==base
    assert record['recognition_complete'] is False
    assert all(fallback['stats'][name]==0 for name in stream_float.INVARIANCE_COUNTERS)
    monkeypatch.setattr(stream_float,'NATIVE_MEMORY_LIMIT',base+schedule)
    admitted=stream_float.solve(model,invariant_updates=True,deadline=time.monotonic()+30)
    assert admitted['stats']['tree_updates']<legacy['stats']['tree_updates']
    assert admitted['stats']['native_allocation_bound_bytes']==base+schedule
    owned,=admitted['stats']['leaf_invariance']['components']
    assert owned['status']=='ACTIVE' and owned['recognition_complete'] is True
    assert owned['metadata_bound_bytes']==schedule and owned['available_metadata_bytes']==schedule
    assert owned['counters']=={name:admitted['stats'][name] for name in stream_float.INVARIANCE_COUNTERS}
    assert owned is not record and record['counters'] is None
    assert admitted['stats']['omitted_tree_updates']==legacy['stats']['tree_updates']-admitted['stats']['tree_updates']
    assert admitted['stats']['omitted_tree_mults']==legacy['stats']['mults']-admitted['stats']['mults']
    monkeypatch.setattr(stream_float,'NATIVE_MEMORY_LIMIT',base-1)
    with pytest.raises(stream_float.stream.UnsupportedError,match='working-buffer reservation'):
        stream_float.solve(model,invariant_updates=True,deadline=time.monotonic()+30)


def test_schedule_is_owned_per_call_and_rebuilt_after_input_changes(native_pair):
    lib=native_pair['candidate'];m,n=3,4;constant=raw_values(m,n,'constant')
    first=native_call(lib,m,n,constant,invariant=True)
    dense=raw_values(m,n,'dense')
    middle=native_call(lib,m,n,dense,invariant=True)
    final=native_call(lib,m,n,constant,invariant=True)
    assert middle['schedule']['invariant']==middle['schedule']['omitted_updates']==0
    assert first==final
    # The first detached diagnostic remains a snapshot, not a mutable singleton.
    assert first['schedule']['invariant']==m*(2*n+1)


@pytest.mark.parametrize('m,n,status',[(1,1<<28,8),(62,0,3),(-1,0,3),(0,-1,3),(63,0,3)])
def test_raw_dimension_event_and_total_memory_gates_precede_source_access(native_pair,m,n,status):
    # Deliberately only one source/output slot: admission must fail before any
    # dimension-sized read, allocation, or output publication can be attempted.
    source=(C.c_double*1)(1.0);nums=(C.c_double*1)(7.25);exps=(C.c_uint64*1)(123)
    z=C.c_double(7.25);ez=C.c_uint64(123);counts=(C.c_uint64*14)(*([123]*14))
    result=native_pair['candidate'].stream_run_invariant(
        m,n,source,source,source,time.monotonic()+30,nums,exps,C.byref(z),C.byref(ez),counts,(1<<64)-1)
    assert result==status
    assert nums[0]==z.value==7.25 and exps[0]==ez.value==123
    assert list(counts)[:12]==[0]*12 and list(counts)[12:]==[123,123]


@pytest.mark.parametrize('m,n',[(True,1),(1,False),(-1,0),(63,0),(1,-1),(0,(1<<28)+1),(62,1<<24)])
def test_python_metadata_bound_rejects_nonintegral_or_unsafe_dimensions(m,n):
    with pytest.raises(stream_float.stream.UnsupportedError,match='dimension limit'):
        stream_float._invariance_metadata_bound(m,n)


@pytest.mark.parametrize('queries',[None,()])
def test_many_components_bound_detail_prefix_without_dropping_global_work(bound_public_native,queries):
    component_count=21
    model=dict(cards=[2]*(2*component_count),evidence={},factors=[
        dict(scope=(2*i,2*i+1),values=[1,1,1,2]) for i in range(component_count)])
    legacy=stream_float.solve(model,query_variables=queries,invariant_updates=False,deadline=time.monotonic()+30)
    result=stream_float.solve(model,query_variables=queries,invariant_updates=True,deadline=time.monotonic()+30)
    stats=result['stats'];details=stats['leaf_invariance']
    assert result['intervals']==legacy['intervals'] and result['points']==legacy['points']
    assert result['certificate']['components']==legacy['certificate']['components']
    assert len(result['certificate']['components'])==component_count
    assert details['total_components']==details['processed_components']==component_count
    assert details['record_limit']==details['retained_components']==len(details['components'])==16
    assert details['dropped_components']==component_count-16
    assert details['record_bytes']==4096 and details['record_byte_limit']==64*1024
    assert details['retained_record_bound_bytes']==16*4096<=details['record_byte_limit']
    assert 'prefix' in details['detail_scope'].lower()
    assert details['status_counts']==dict(ACTIVE=component_count,LOCAL_MEMORY=0,DISABLED=0)
    # Independent per-component count: two one-multiply pair trees are built;
    # one Gray transition updates only fixed-b=1 (one multiply). Global work is
    # two adds and one multiply per configuration. Full recovery adds three
    # adds and six multiplies; empty recovery adds nothing. The invariant unary
    # update has depth zero and the invariant fixed-b=0 update has depth one.
    expected=[2,7,11,1] if queries is None else [2,4,5,1]
    old_expected=[2,7,12,3] if queries is None else [2,4,6,3]
    for key,value,old in zip(('configurations','adds','mults','tree_updates'),expected,old_expected):
        assert stats[key]==component_count*value
        assert legacy['stats'][key]==component_count*old
    per=dict(zip(stream_float.INVARIANCE_COUNTERS,(3,2,1,2,1,0,1,1)))
    for key,value in per.items():
        assert stats[key]==component_count*value
        assert sum(record['counters'][key] for record in details['components'])==16*value
    assert stats['leaf_schedule_complete']==component_count>details['retained_components']
    assert stats['source_entries_validated']==4*component_count
    assert stats['source_conversions_checked']==8*component_count
    for record in details['components']:
        assert record['status']=='ACTIVE' and record['recognition_complete'] is True
        assert (record['conditioned'],record['independent'])==(1,1)
        assert record['counters']==per
    if queries is None:
        local=dict(cards=[2,2],evidence={},factors=[dict(scope=(0,1),values=[1,1,1,2])])
        z,rows=exact_model(local)
        assert z==5 and rows[0][1]/z==rows[1][1]/z==F(3,5)
        for v,intervals in enumerate(result['intervals']):
            for state,(lo,hi) in enumerate(intervals):assert lo<=rows[v%2][state]/z<=hi
    else:
        assert result['intervals']==result['points']==[None]*(2*component_count)
        assert stats['recovery_adds']==stats['numerator_mults']==stats['suffix_mults']==0
