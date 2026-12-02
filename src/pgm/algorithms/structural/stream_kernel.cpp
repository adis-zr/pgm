#include <cmath>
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
// Fixed product-tree topology, stored by node across independent trees. Each
// multiplication has exactly the legacy children and rounding label. This is
// a layout change, not a new elimination/recovery order. The checked products
// are separated from bookkeeping so independent trees can execute together.
struct FixedForest {
 size_t base, width; Kernel* k;
 std::vector<double> x; std::vector<uint64_t> e;
 void level(size_t node) {
#if defined(__clang__)
#pragma clang fp exceptions(ignore)
#pragma clang loop vectorize(enable)
#endif
  for(size_t j=0;j<width;++j)
   x[node*width+j]=x[2*node*width+j]*x[(2*node+1)*width+j];
  k->muls+=width;
  for(size_t j=0;j<width;++j){
   const size_t at=node*width+j,l=2*node*width+j,r=(2*node+1)*width+j;
   if((j&1023)==1023)k->poll();
   const double z=x[at];
   if(!std::isfinite(z) || (x[l]>0 && x[r]>0 && (z<2*DBL_MIN || z>DBL_MAX/2)))k->status=1;
   e[at]=e[l]+e[r]+1;if(e[at]>=(uint64_t(1)<<52))k->status=4;
  }
 }
 FixedForest(int m,int n,const double* rho,const double* psi,Kernel* kk):width(2*size_t(n)),k(kk){
  k->poll();base=1;while(base<size_t(m)+1)base*=2;
  x.assign(2*base*width,1.0);e.assign(2*base*width,0);
  for(size_t j=0;j<width;++j){x[base*width+j]=rho[j];e[base*width+j]=1;}
  for(int i=0;i<m;++i)for(size_t j=0;j<width;++j){
   size_t at=(base+size_t(i)+1)*width+j;
   x[at]=psi[4*(size_t(i)*size_t(n)+j/2)+j%2];e[at]=1;
  }
  for(size_t node=base-1;node>0;--node){level(node);if((node&1023)==0)k->poll();}
  k->poll();
 }
 void set_all(size_t leaf,const double* row,int a){
  size_t node=base+leaf;
  for(size_t j=0;j<width;++j){x[node*width+j]=row[4*(j/2)+2*size_t(a)+j%2];e[node*width+j]=1;}
  while(node>1){node/=2;level(node);}
  k->updates+=width;k->poll();
 }
 V root(size_t j)const{return {x[width+j],e[width+j]};}
};
// The legacy specialization retains its arithmetic and four-counter ABI.  A
// query mask only projects numerator recovery; every configuration still
// contributes to the full component normalizer and its rounding certificate.
template<bool Projected,bool ReportFailureCounts=false>
static int stream_run_impl(int m,int n,const double* phi,const double* rho,
 const double* psi,double deadline_abs,double* nums,uint64_t* exps,double* zout,
 uint64_t* ezout,uint64_t* counts,const uint8_t* selected) {
 Kernel k; k.deadline=deadline_abs;
 uint64_t recovery_adds=0,numerator_muls=0,suffix_muls=0;
 auto report_base=[&](){
  counts[0]=k.configs;counts[1]=k.adds;counts[2]=k.muls;counts[3]=k.updates;
  if constexpr(Projected){counts[4]=recovery_adds;counts[5]=numerator_muls;counts[6]=suffix_muls;}
 };
 // Only internal delegation requests counters on early/caught refusals. The
 // exported legacy entrypoints retain their previous output behavior.
 auto fail=[&](int status){if constexpr(ReportFailureCounts)report_base();return status;};
 try {
 k.poll(); if(k.status)return fail(k.status);
 if(std::fegetround()!=FE_TONEAREST || m<0 || n<0 || m>=63) return fail(3);
 uint64_t selected_a=0;
 int first_b=0;
 if constexpr(Projected){
  if(!selected)return fail(7);
  first_b=n;
  for(int i=0;i<m+n;++i){
   if((i&1023)==0){k.poll();if(k.status)return fail(k.status);}
   if(selected[i]>1)return fail(7);
   if(i<m && selected[i])selected_a|=uint64_t(1)<<i;
   if(i>=m && selected[i] && first_b==n)first_b=i-m;
  }
 }
 // Linux CPython time.monotonic and this CLOCK_MONOTONIC share one epoch/suspend policy.
 std::vector<double> leaves(std::max(1,m),1.0);
 for(int i=0;i<m;++i)leaves[i]=phi[2*i];
 Tree ut(leaves,&k);
 FixedForest qt(m,n,rho,psi,&k);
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
   qt.set_all(size_t(i)+1,psi+4*size_t(i)*size_t(n),a);
  }
  for(int j=0;j<n;++j)ss[j]=k.add(qt.root(2*j),qt.root(2*j+1));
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
    V term=k.mul(k.mul(pre[j],qt.root(2*j+1)),suffix);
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
 report_base();
 *zout=Z.x;*ezout=Z.e;
 for(int i=0;i<m+n;++i){nums[i]=N[i].x;exps[i]=N[i].e;}
 return k.status;
 }catch(const std::bad_alloc&){return fail(5);}catch(...){return fail(6);}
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

// Additive ABI: static equality of converted source bits, never exact-factor
// independence or dynamic ancestor reuse. The legacy symbols above are intact.
#include <cstring>
static bool same_leaf_bits(double a,double b){
 uint64_t aa,bb;std::memcpy(&aa,&a,sizeof aa);std::memcpy(&bb,&b,sizeof bb);return aa==bb;
}
static bool checked_add_u64(uint64_t a,uint64_t b,uint64_t& out){
 if(a>UINT64_MAX-b)return false;out=a+b;return true;
}
static bool checked_mul_u64(uint64_t a,uint64_t b,uint64_t& out){
 if(b && a>UINT64_MAX/b)return false;out=a*b;return true;
}
static int invariant_admission(int m,int n,bool projected,uint64_t cap,
 uint64_t& slots,uint64_t& required){
 if(m<0 || n<0 || m>=63 || n>(1<<28))return 3;
 uint64_t mn,term,base_bound,rows=uint64_t(1)<<m,treebase=1;
 if(!checked_mul_u64(uint64_t(m),uint64_t(n),mn) || mn>uint64_t(std::numeric_limits<int>::max())/4)return 3;
 while(treebase<uint64_t(m)+1)treebase*=2;
 if(!checked_mul_u64(2,mn,slots) || slots>uint64_t(std::numeric_limits<size_t>::max())/sizeof(uint32_t))return 8;
 if(!checked_mul_u64(8,mn,required) || !checked_mul_u64(16,uint64_t(m)+1,term)
    || !checked_add_u64(required,term,required) || !checked_add_u64(required,4096,required))return 8;
 if(!checked_mul_u64(2*uint64_t(n),2*treebase*16+128,base_bound)
    || !checked_mul_u64(32,mn,term) || !checked_add_u64(base_bound,term,base_bound)
    || !checked_mul_u64(256,uint64_t(m)+uint64_t(n)+1,term)
    || !checked_add_u64(base_bound,term,base_bound))return 8;
 if(projected && !checked_add_u64(base_bound,uint64_t(m)+uint64_t(n)+24,base_bound))return 8;
 const uint64_t limit=uint64_t(512)*1024*1024;
 if(base_bound>limit || required>limit-base_bound || required>cap)return 8;
 // Same conservative event bound as Python, now checked for the raw new ABI.
 uint64_t bits=0;for(uint64_t v=treebase;v;v>>=1)++bits;
 uint64_t events,per;
 if(!checked_mul_u64(2*uint64_t(n)+1,2*treebase,events)
    || !checked_mul_u64(2*uint64_t(n)+1,bits+1,per)
    || !checked_add_u64(per,8*uint64_t(n)+2*uint64_t(m)+8,per)
    || !checked_mul_u64(rows,per,term) || !checked_add_u64(events,term,events))return 3;
 return 0;
}

template<bool Projected>
static int stream_run_invariant_impl(int m,int n,const double* phi,const double* rho,
 const double* psi,double deadline_abs,double* nums,uint64_t* exps,double* zout,
 uint64_t* ezout,uint64_t* counts,const uint8_t* selected,uint64_t schedule_byte_cap){
 Kernel k;k.deadline=deadline_abs;
 uint64_t recovery_adds=0,numerator_muls=0,suffix_muls=0,extra[8]={};
 auto report=[&](){
  counts[0]=k.configs;counts[1]=k.adds;counts[2]=k.muls;counts[3]=k.updates;
  if constexpr(Projected){counts[4]=recovery_adds;counts[5]=numerator_muls;counts[6]=suffix_muls;}
  for(size_t i=0;i<8;++i)counts[(Projected?7:4)+i]=extra[i];
 };
 try{
  k.poll();if(k.status){report();return k.status;}
  uint64_t slots=0,required=0;
  int admission=invariant_admission(m,n,Projected,schedule_byte_cap,slots,required);
  if(admission){report();return admission;}
  uint64_t selected_a=0;int first_b=0;
  if constexpr(Projected){
   if(!selected){report();return 7;}first_b=n;
   for(int i=0;i<m+n;++i){
    if((i&1023)==0){k.poll();if(k.status){report();return k.status;}}
    if(selected[i]>1){report();return 7;}
    if(i<m && selected[i])selected_a|=uint64_t(1)<<i;
    if(i>=m && selected[i] && first_b==n)first_b=i-m;
   }
  }
  std::vector<size_t> offsets(size_t(m)+1,0);
  std::vector<uint8_t> unary(size_t(m),0);
  std::vector<uint32_t> pair_ids;pair_ids.reserve(size_t(slots));
  for(int i=0;i<m;++i){
   k.poll();if(k.status){report();return k.status;}
   unary[i]=!same_leaf_bits(phi[2*i],phi[2*i+1]);
   ++extra[0];++extra[unary[i]?2:1];offsets[i]=pair_ids.size();
   for(int j=0;j<n;++j){
    if((j&1023)==0){k.poll();if(k.status){report();return k.status;}}
    for(int b=0;b<2;++b){
     const size_t at=4*(size_t(i)*size_t(n)+size_t(j))+size_t(b);
     bool varies=!same_leaf_bits(psi[at],psi[at+2]);
     ++extra[0];++extra[varies?2:1];if(varies)pair_ids.push_back(uint32_t(2*j+b));
    }
   }
  }
  offsets[m]=pair_ids.size();k.poll();if(k.status){report();return k.status;}extra[7]=1;
  if(extra[1]==0){
   // Completed recognition proves that no tree update can be omitted. Keep
   // its charged metadata and diagnostics, but use the existing dense loop
   // without per-transition schedule lookups or zero-omission accounting.
   int status=stream_run_impl<Projected,true>(m,n,phi,rho,psi,deadline_abs,
                                            nums,exps,zout,ezout,counts,selected);
   // Each entered legacy transition reaches ++configs, even after a poll
   // marks a refusal; the loop has no allocation/throw sites. Pre-loop stops
   // have zero configurations. These are actual handled flips, not a plan.
   extra[5]=counts[0]?counts[0]-1:0;
   for(size_t i=0;i<8;++i)counts[(Projected?7:4)+i]=extra[i];
   // Outer report() would overwrite the delegated arithmetic with zeros.
   return status;
  }
  std::vector<double> leaves(std::max(1,m),1.0);
  for(int i=0;i<m;++i)leaves[i]=phi[2*i];
  Tree ut(leaves,&k);std::vector<Tree> qt;qt.reserve(2*n);
  for(int j=0;j<n && !k.status;++j)for(int b=0;b<2 && !k.status;++b){
   std::vector<double> x(m+1,1.0);x[0]=rho[2*j+b];
   for(int i=0;i<m;++i)x[i+1]=psi[4*(i*n+j)+b];
   qt.emplace_back(x,&k);k.poll();
  }
  uint64_t unary_depth=0,pair_depth=0;
  for(size_t v=ut.base;v>1;v>>=1)++unary_depth;
  if(n && !k.status)for(size_t v=qt[0].base;v>1;v>>=1)++pair_depth;
  V Z={0,0};std::vector<V> N(m+n,{0,0}),ss(n),pre(n+1);
  const uint64_t total=uint64_t(1)<<m;
  for(uint64_t step=0;step<total;++step){
   if((step&1023)==0){k.poll();if(k.status)break;}
   if(k.status)break;
   uint64_t gray=step^(step>>1);
   if(step){
    int i=__builtin_ctzll(step);int a=(gray>>i)&1;
    if(unary[i])ut.set(i,phi[2*i+a]);
    const size_t begin=offsets[i],end=offsets[i+1];
    if(end-begin==2*size_t(n)){
     // All varying pairs use the unchanged dense j/b loop, even when only
     // the unary leaf is invariant. No per-pair scheduler lookup is added.
     for(int j=0;j<n;++j){for(int b=0;b<2;++b)
      qt[2*j+b].set(i+1,psi[4*(i*n+j)+2*a+b]);
      if((j&1023)==0)k.poll();
     }
     ++extra[5];
    }else{
     // Every entered sparse transition polls, including an empty list.
     // As in the legacy loop, a marked refusal finishes this one transition.
     k.poll();
     for(size_t at=begin;at<end;++at){
      uint32_t id=pair_ids[at];size_t j=id/2,b=id%2;
      qt[id].set(i+1,psi[4*(size_t(i)*size_t(n)+j)+2*size_t(a)+b]);
      if(((at-begin)&511)==511)k.poll();
     }
     ++extra[6];
    }
    const uint64_t omitted_pairs=2*uint64_t(n)-uint64_t(end-begin);
    extra[3]+=uint64_t(!unary[i])+omitted_pairs;
    extra[4]+=uint64_t(!unary[i])*unary_depth+omitted_pairs*pair_depth;
   }
   for(int j=0;j<n;++j)ss[j]=k.add(qt[2*j].root(),qt[2*j+1].root());
   pre[0]=ut.root();for(int j=0;j<n;++j)pre[j+1]=k.mul(pre[j],ss[j]);
   V W=pre[n];Z=k.add(Z,W);
   if constexpr(Projected){
    uint64_t pending=gray&selected_a;
    while(pending){int i=__builtin_ctzll(pending);pending&=pending-1;++recovery_adds;N[i]=k.add(N[i],W);}
   }else{for(int i=0;i<m;++i)if((gray>>i)&1)N[i]=k.add(N[i],W);}
   V suffix={1,0};
   for(int j=n-1;j>=first_b;--j){
    if(!Projected || selected[m+j]){
     V term=k.mul(k.mul(pre[j],qt[2*j+1].root()),suffix);
     N[m+j]=k.add(N[m+j],term);
     if constexpr(Projected){++recovery_adds;numerator_muls+=2;}
    }
    if(!Projected || j>first_b){suffix=k.mul(suffix,ss[j]);if constexpr(Projected)++suffix_muls;}
   }
   ++k.configs;
  }
  k.poll();report();*zout=Z.x;*ezout=Z.e;
  for(int i=0;i<m+n;++i){nums[i]=N[i].x;exps[i]=N[i].e;}
  return k.status;
 }catch(const std::bad_alloc&){report();return 5;}catch(...){report();return 6;}
}
extern "C" int stream_run_invariant(int m,int n,const double* phi,const double* rho,
 const double* psi,double deadline_abs,double* nums,uint64_t* exps,double* zout,
 uint64_t* ezout,uint64_t* counts,uint64_t schedule_byte_cap){
 return stream_run_invariant_impl<false>(m,n,phi,rho,psi,deadline_abs,nums,exps,zout,ezout,counts,nullptr,schedule_byte_cap);
}
extern "C" int stream_run_query_invariant(int m,int n,const double* phi,const double* rho,
 const double* psi,double deadline_abs,double* nums,uint64_t* exps,double* zout,
 uint64_t* ezout,uint64_t* counts,const uint8_t* selected,uint64_t schedule_byte_cap){
 return stream_run_invariant_impl<true>(m,n,phi,rho,psi,deadline_abs,nums,exps,zout,ezout,counts,selected,schedule_byte_cap);
}
