"""Integer/rational discharge of the worst-case inequalities in THEORY and RANGE."""
from fractions import Fraction as F
from math import comb, factorial
import json

r=128
pmin,pmax=256,292
eta=F(1,2**(pmin-1))
def pow2(k): return F(2)**k
K=sum(comb(r,i) for i in range(4))
H=sum(comb(r-1,i) for i in range(3))
assert K==349633 and H==8129
assert (13*r*r+1).bit_length()==18 and 256+2*18==pmax
assert F(1,64*4*127)>pow2(-15) and F(1,16*r)==pow2(-11)
assert F(2,15)+F(4,3)*F(1,4)<1
assert 2**30*eta<F(1,4)
# d eta relative error embeds in a symmetric cost 2d whenever 2d eta <= 1/4.
# Bernoulli gives (1-eta)^m >= 1-m eta and (1-eta)^(-m) >= 1+m eta.
table={}
def check(key,actual,limit):
    assert actual<=limit,(key,actual,limit)
    table[key]=[actual,limit]
def B(n): return 1<<n
check('failure_cost',1+3*(2+1),10)
check('success_relative_units',8*(2*10+2),256)
check('success_cost',2*256,512)
check('prior_cost',2*r+3*4,268)
check('mass_and_removed_cost',268+r+r*(512+2)+1+513,B(17))
check('positive_sum_cost',B(17)+K,B(19))
check('count_tail_cost',3*r,384)
check('odds_square_sum_cost',2*3+1+r,135)
check('theta_cost',2*(2+1),6)
check('changed_square_cost',2*(3+6+1)+1,21)
check('tilt_product_cost',r*(1+6+1+1+1),1280)
check('inner_abs',2*512+4,B(11))
check('u_v_abs',512+r*(B(11)+4),B(19))
check('square_u_abs',3*B(19)+4,B(21))
check('e2_abs',B(21)+B(19)+4,B(22))
check('bracket_abs',B(22)+B(19)+8,B(23))
check('retained_tilt_abs',2*B(23)+3*512+8,B(25))
check('tilt_tail_abs',B(25)+2560+8+2*6+8,B(26))
check('cap_abs',3*B(26)+768+3*8,B(28))
check('H_abs',8*(2*B(20)+4)+B(20)+4,B(25))
check('prefix_complement_relative',4*4,16)
check('prefix_decrease_cost',B(17)+r*2+32+1+H,B(18))
check('current_abs',B(25)+r*(B(19)+4),B(27))
check('gate_abs',B(27)+B(25)+4,B(28))
e=B(30)*eta
assert e<pow2(-20) and pow2(-16)-e>pow2(-17)
assert 2*e+4*eta<=3*e and 1+6*e*2**17<2
assert 2*(6*e*2**17+2*eta)<=B(52)*eta<=B(96)*eta<=B(120)*eta
assert (2**40).bit_length()<=pmin
# Range indices. The rules follow RANGE.md, including signed pre-clip results.
P=pmax
state=128+3*15+2*3*128
a=3*r
assert state==941 and a==384
uv=2*(15+2*11)+P
ua=8
cur=state+P
ca=a+20+1+3+1
dec=state+11*r+2
for i in range(r):
    uv=max(uv,74+P)+P
    ua=max(ua,1)+1
    cur=max(cur,dec)+P
    ca=max(ca,a+3+20)+1
assert (uv,ua,cur,ca)==(37742,136,39727,537)
e2=2*uv+P+1
tilt=128+e2+P+2
cap=max(15*r,tilt)+3*P
assert (e2,tilt,cap)==(75777,76199,77075)
ql=max(cur+P,cap)+a+20+1
qa=ca+2+512
assert (ql,qa,qa+40)==(77480,1051,1091)
assert 80000>=ql and qa+40<=1200
assert 2**(405+557+291)<10**400
assert -1073741823 < 1-80000 and 1201 < 1073741823
# Uniform, independent of support, p >= 256. D uses the minimum over r.
widths={}
for profile,d,den,k,goal in [('A',1,64,2,'0.00015'),('B',1,4,3,'0.0072'),
                             ('C',2,64,3,'0.00016'),('D',1,4,3,None)]:
    h=F(1,16); mu=F(1,den)
    Z=h**d*(1-mu)*F(121,128)**(128 if profile=='D' else 1)
    assert Z>pow2(-16)
    U=sum(comb(d,i)*h**i*(1-h)**(d-i)*mu**(k+1-i)/factorial(k+1-i) for i in range(d+1))
    W=U/(Z+U)+2**120*eta+pow2(-39)
    if goal: assert W<F(goal)<F(1,100)
    else: assert W>F(1,100)
    widths[profile]=dict(k=k,Z_min=str(Z),U=str(U),width_bound=str(W),
        ceil_trillionths=-((-W*10**12)//1))
print(json.dumps(dict(inequalities_actual_limit=table,uniform=widths,
    range=[-80000,1200],precision=[pmin,pmax],K3=K,H3=H),indent=2,sort_keys=True))
