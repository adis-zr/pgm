// FM45 derived from the frozen FM44 kernel. One fresh chain per call. Never continue after an ambiguous draw.
// Compile without reassociation, contraction or reciprocal substitution.
#include <cfenv>
#include <limits>
#include <vector>
#include <cstdint>
#include <cmath>
#include <random>
#include <algorithm>
#include <chrono>
using namespace std;
using u64=uint64_t;
constexpr double Q=4294967296., pad=0x1p-37;
constexpr double shifts[]={0.0625,0.25,1.,4.,16.,64.};
constexpr int H=6, S=1+2*H;
struct Edge {int j; const double *row;};
struct Chain {
    int n;
    const int *k,*off,*queries,*plans,*map;
    const double *unary;
    vector<vector<Edge>> adj;
    vector<int> x, visits, snap, next;
    vector<u64> sum, frozen;
    mt19937_64 gen;
    const int *decoded=nullptr;
    const double *prob=nullptr;
    int total_queries, count, mode;
    Chain(int n,const int* k,const int *off,const int *start,const int *nbr,
          const int *where,const double *data,const double *unary,
          const int *qr,const int *map,const int *plans,int count,u64 seed,int mode):
        n(n),k(k),off(off),queries(qr),plans(plans),map(map),unary(unary),adj(n),x(n),
        visits(n),snap(n),next(n),sum(S*qr[n]),frozen(sum),gen(seed),total_queries(qr[n]),count(count),mode(mode) {
        for(int i=0;i<n;i++) for(int r=start[i];r<start[i+1];r++)
            adj[i].push_back({nbr[r],data+where[r]});
    }
    template<int K> inline int update(int i,bool record){
        const int d=K?K:k[i];
        double w[32];
        for(int a=0;a<d;a++) w[a]=unary[off[i]+a];
        for(const auto &e:adj[i]){
            const double *f=e.row+x[e.j]*d;
            for(int a=0;a<d;a++)w[a]*=f[a];
        }
        double z=0;
        for(int a=0;a<d;a++) z+=w[a];
        const double u=(gen()>>11)*0x1p-53, t=u*z;
        int draw=0;
        double c=w[0];
        while(draw<d-1){
            if(abs(t-c)<=pad*z) return 1;
            if(t<c)break;
            c+=w[++draw];
        }
        if(record && queries[i]<queries[i+1] && next[i]<count){
            const int l=queries[i],h=queries[i+1];
            const double inv=1/z;
            for(int a=l;a<h;++a){
                double y;
                if(mode!=0)return 2;
                else if(map[a]<0){
                    const int *key=decoded+2*(-map[a]-1);
                    int other=key[0];
                    const double *row=prob+key[1]+(other<0?0:x[other]*d);
                    double v=0;
                    for(int s=0;s<d;s++)v+=w[s]*row[s];
                    y=v*inv;
                } else if(h-l==d && map[a]==int(1U<<(a-l))) y=w[a-l]*inv;
                else{
                    double v=0;
                    for(unsigned mask=(unsigned)map[a];mask;mask&=mask-1)v+=w[__builtin_ctz(mask)];
                    y=v*inv;
                }
                u64 *s=&sum[S*a]; s[0]+=u64(Q*y);
                // ceil upwards via extra units. pad includes normalizing sums & conversion.
                for(int j=0;j<H;j++){
                    s[1+j]+=u64(Q/(shifts[j]+(y-pad)))+2;
                    s[1+H+j]+=u64(Q/(shifts[j]+(1-y-pad)))+2;
                }
            }
            if(++visits[i]==plans[next[i]]){
                ++next[i]; snap[i]=visits[i];
                copy(sum.begin()+l*S,sum.begin()+h*S,frozen.begin()+l*S);
            }
        }
        x[i]=draw;return 0;
    }
    int step(bool record){
        // Rejection for exactly uniform sites under the random-bit assumption.
        u64 u;
        const u64 rem=(-u64(n))%n;
        do {u=gen();}while(u<rem);
        int i=int(u%n);
        int r=k[i]==4?update<4>(i,record):k[i]==2?update<2>(i,record):update<0>(i,record);
        return r;
    }
};
extern "C" {
Chain* create(int n,const int *k,const int *off,const int *start,const int *nbr,
          const int *where,const double *data,const double *unary,
          const int *qr,const int *map,const int *plans,int count,u64 seed,int mode){
    if(fegetround()!=FE_TONEAREST || !numeric_limits<double>::is_iec559)return nullptr;
    try{return new Chain(n,k,off,start,nbr,where,data,unary,qr,map,plans,count,seed,mode);}
    catch(...){return nullptr;}
}
void attach(Chain *s,const int *idx,const double *p){s->decoded=idx;s->prob=p;}
int run(Chain *s,int steps,int record){for(int j=0;j<steps;j++)if(s->step(record))return 1;return 0;}
void snapshot(Chain *s,int *visits,u64 *out){
    copy(s->snap.begin(),s->snap.end(),visits);copy(s->frozen.begin(),s->frozen.end(),out);
}
void destroy(Chain *s){delete s;}
}
