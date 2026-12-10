// Conditional moments over a Cartesian product of two separator tables.
// All leaves binary. A checked host bound covers all intermediate ranges.
#include <cstdint>
#include <cmath>
#include <cfenv>
#include <chrono>
#include <algorithm>
#include <vector>
#include <limits>
using namespace std;
constexpr int W=128;
static_assert(numeric_limits<double>::is_iec559 && numeric_limits<double>::digits==53);
extern "C" int split_sum(int h,int w,int r,const double *A,const double *B,
                         int nr,double *rows,double *cols,
                         double *right,double budget){
    if(fegetround()!=FE_TONEAREST || h<=0 || w<=0 || r<0 || nr<0 || nr>r)return 1;
    auto t=chrono::steady_clock::now();
    alignas(64) double mass[W],sum[W];
    vector<double> response(W*nr);
    for(int i=0;i<h;i++){
        if((i%4)==0 && chrono::duration<double>(chrono::steady_clock::now()-t).count()>budget)return 2;
        const double *a=A+i*(1+2*r);
        for(int j=0;j<w;j+=W){
            const int n=min(w-j,W);
            const double *b=B+j;
            for(int u=0;u<n;u++)mass[u]=a[0]*b[u];
            for(int l=0;l<r;l++){
                const double *s=b+(1+2*l)*w,*v=s+w;
                const double f=a[1+2*l],g=a[2+2*l];
                // Leaves reordered with queried ones first.
                if(l<nr) {
                    double *y=response.data()+l*W;
                    for(int u=0;u<n;u++){
                        double one=g*v[u],z=f*s[u]+one;
                        mass[u]*=z; y[u]=one/z;
                    }
                } else {
                    for(int u=0;u<n;u++)mass[u]*=f*s[u]+g*v[u];
                }
            }
            for(int u=0;u<n;u++)cols[j+u]+=mass[u];
            // Fixed independent lanes for short reductions. No fast-math.
            for(int l=-1;l<nr;l++){
                if(l>=0){
                    const double *y=response.data()+l*W;
                    for(int u=0;u<n;u++)sum[u]=mass[u]*y[u];
                }
                const double *terms=l<0?mass:sum;
                double lane[16]={};
                for(int u=0;u<n;u+=16)
                    for(int v=0;v<min(16,n-u);v++)lane[v]+=terms[u+v];
                double tmp=0;
                for(double q:lane)tmp+=q;
                if(l<0)rows[i]+=tmp;
                else right[l*h+i]+=tmp;
            }
        }
    }
    return 0;
}
