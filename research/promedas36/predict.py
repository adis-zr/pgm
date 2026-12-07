"""Input-only bounds and explicitly fallible timing/routing forecasts."""
from fractions import Fraction as F
from math import comb, factorial
from pathlib import Path
from .common import read,save

def prediction(task):
    m=read(task['semantic']);R=m['R'];M=m['M'];S=task['S'];n=m['n'];E=m['incidences']
    wanted={v for v,s in task['queries']};L=G=H=0
    for c in m['chains']:
        ps=[p for p in c['prefixes'] if p['variable'] in wanted]
        if ps:L+=max(p['length'] for p in ps);G+=len(ps);H+=1
    T=len(wanted.intersection(range(R)));q=len(task['queries']);s=S+q+1;p=256+2*(S+2*n+1).bit_length()
    K2=1+R+comb(R,2);K3=K2+comb(R,3);H3=1+R-1+comb(R-1,2);J=M*(M+1)//2
    bound=4096+256*s+256*s*s
    rare=64+40*R+6*M+16*K2+22*R*E+28*J+24*M*E+6*L+6*R*L+4*G+7*q+4*E
    three=64+40*R+12*M+20*K3+26*H3*E+6*L+6*H3*L+4*G+7*q+4*E
    signed=None if M>=bound.bit_length() else (64+40*S+((1<<M)-1)*(2*R+2)+(1<<M)*(6*R+4+6*T)
                            +(1<<(M-1))*(2*H+10*L+6*G)+4*G+2*H+2*T+6*q)
    mems={'rare':(1<<20)+2048*(K2+s),'three':(1<<20)+(4096+32*((p+7)//8))*(K3+s),
          'findings':(1<<20)+2048*s+1024*R*(M+3)}
    prices={'rare':rare,'findings':signed,'three':three};quotes={}
    for arm,value in prices.items():
        reason='WORK' if value is None or value>bound else 'MEMORY' if mems[arm]>2<<30 else 'ADMITTED_AT_MAX_WORKSPACE'
        quotes[arm]=dict(endpoints=value,workspace_bytes=mems[arm],reason=reason)
    mu=F(m['ordinary_mean']);h=F(1,16);d=len(m['drivers'])
    fail=[F(c['leak'])*product(F(c['theta'].get(str(i),'1')) for i in m['drivers']) for c in m['chains']]
    product_support=product(1-x for x in fail)
    union_support=max(F(0),1-sum(fail));Zlo=h**d*(1-mu)*max(union_support,product_support)
    tails={}
    for k in (2,3):
        U=sum(F(comb(d,j))*h**j*(1-h)**(d-j)*mu**(k+1-j)/factorial(k+1-j) for j in range(d+1))
        tails[str(k)]=dict(upper=str(U),width_upper=str(U/(Zlo+U)),sufficient=U/(Zlo+U)<F(1,100))
    profile=m['profile'];method='rare' if profile=='A' else 'rare then three'
    if profile=='A':category='COMPLETE_EXPECTED';limit='none forecast';seconds=2+14*(R/64)**3
    elif profile=='B':
        seconds=4+51.575*(R/64)**4*(.65 if task['scope']=='FOCUSED' else 1)
        category='COMPLETE_EXPECTED' if R<=64 else 'CERTIFIABLE_BUT_RESOURCE_LIMITED'
        limit='none forecast' if R<=64 else 'three workspace' if R==128 else 'deadline after rare'
    elif profile=='C':
        seconds=4+51.575*(R/64)**4*.5*(.65 if task['scope']=='FOCUSED' else 1)
        category='COMPLETE_EXPECTED' if R<=64 or (R==96 and task['scope']=='FOCUSED') else 'CERTIFIABLE_BUT_RESOURCE_LIMITED'
        limit='none forecast' if category=='COMPLETE_EXPECTED' else 'three workspace' if R==128 else 'deadline after rare'
    else:
        seconds=4+51.575*(R/64)**4*(.65 if task['scope']=='FOCUSED' else 1)
        category='CERTIFICATE_WIDTH_LIMITED' if R<=64 else 'UNRESOLVED'
        limit='prior-tail certificate forecast; sufficient bound failing does not prove failure' if R<=64 else 'width or deadline; three workspace at 128'
    return dict(id=task['id'],profile=profile,scope=task['scope'],R=R,M=M,n=n,S=S,E=E,L_Q=L,q=q,T=T,G=G,H=H,
                K2=K2,K3=K3,H3=H3,precision_bits=p,s=s,B=bound,quotes=quotes,
                retained_mass_lower=str(Zlo),union_support_lower=str(union_support),product_support_lower=str(product_support),tails=tails,
                category=category,route_forecast=method,first_limit_forecast=limit,
                numerical_assessment='FINITE_DOMAIN_MARGIN' if profile in 'ABC' else 'ARITHMETIC_BOUNDED_CERTIFICATE_MARGIN_UNRESOLVED',
                numerical_domain='R=M <=128; one occurrence per root per finding; lambda<=7/8; no structural zeros in evidence likelihoods',
                timing_forecast_s=seconds,timing_basis='FM35 reviewer full64 51.575s; R^4 continuation, half incidences C, 0.65 focused multiplier; A 14s at64 is declared conservative heuristic, not fitted to fresh data',
                planning_assumption='no affordable exact/easy override; actual remaining workspace may be below 2 GiB; no primary numerical evaluation used')

def product(xs):
    r=F(1)
    for x in xs:r*=x
    return r

if __name__=='__main__':
    import sys
    out=Path(sys.argv[1]);save(out/'PREDICTIONS.json',[prediction(t) for t in read(out/'INVENTORY.json')['tasks']])
