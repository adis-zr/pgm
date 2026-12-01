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
