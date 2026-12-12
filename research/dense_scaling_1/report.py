"""Draw the executive report from the checked tables and review text. No inference."""
import csv,json,sys,math,statistics,collections,textwrap
from pathlib import Path
from fractions import Fraction
from reportlab.pdfgen import canvas
from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics as pm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.utils import simpleSplit

D=Path(sys.argv[1]); out=Path(sys.argv[2])
def read(f):return json.loads((D/(f+'.json')).read_bytes())
def csvs(f):
    with (D/(f+'.csv')).open() as g:return list(csv.DictReader(g))
def num(x):
    return float(x) if x not in (None,'') else None
def fmt(x,d=2,div=1):
    return '—' if x in (None,'') else f'{float(x)/div:,.{d}f}'
def count(x):return fmt(x,0)
def average(a):return sum(a)/len(a)
def bounds(a,d=2):
    return fmt(min(a),d)+'–'+fmt(max(a),d)
def status(r):return r['field']=='True'
def match(a):return a=='True'
rows=csvs('calls'); models=csvs('models'); tests=csvs('strength_test'); curves=csvs('growth')
S=read('summary'); L=read('ledger'); controls=read('controls'); diagnostics=read('reconstructions')
A=S['current'];B=S['previous']; current=[r for r in rows if r['arm']=='current'];previous=[r for r in rows if r['arm']=='previous']
won=[r for r in current if status(r)]; pos={r['slot']:r for r in rows}
lookup={(int(r['n']),r['key'],r['strength'],r['scope'],r['arm']):r for r in rows}
def sub(rs,n):return [r for r in rs if int(r['n'])==n]
def col(rs,name):return [float(r[name]) for r in rs if r.get(name)]
def values(rs,key,default=None):return [r.get(key,default) for r in rs]
def textfile(f):return json.loads((Path(__file__).with_name(f+'.json')).read_bytes())
copy=textfile('editorial')
font_root=Path('/usr/share/fonts/truetype')
for name,path in [('R','artifacts/ibm-plex-sans/IBMPlexSans_400Regular.ttf'),('B','artifacts/ibm-plex-sans/IBMPlexSans_700Bold.ttf'),('M','dejavu/DejaVuSansMono.ttf'),('S','dejavu/DejaVuSerif.ttf')]:
    pm.registerFont(TTFont(name,str(font_root/path)))
W,H=640,840
c=canvas.Canvas(str(out),pagesize=(W,H),invariant=1,pageCompression=1)
c.setTitle('DENSE-SCALING-1  |  The cost of a certified marginal')
c.setAuthor('PGM research · DENSE-SCALING-1')
navy='#132D40';body='#203A4C';gray='#506772';line='#C9D8D9';teal='#006C62';pale='#E5F4EF';orange='#AC480F';rust='#A73630';blue='#28638D';light='#F1F5F6';cream='#FFF1E3';white='#FFFFFF'
def rect(x,y,w,h,fill):
    c.setFillColor(HexColor(fill));c.rect(x,H-y-h,w,h,stroke=0,fill=1)
def rule(x,y,x1,y1=None,color=line,th=.6):
    c.setLineWidth(th);c.setStrokeColor(HexColor(color));c.line(x,H-y,x1,H-(y1 or y))
def text(x,y,t,size=10,font='R',color=body,align='left',width=None):
    t=str(t);ww=pm.stringWidth(t,font,size)
    if width and ww>width:
        if width/ww<.85:print('tight',page,round(width/ww,2),str(t)[:95])
        size*=width/ww
    c.setFillColor(HexColor(color));c.setFont(font,size)
    {'right':c.drawRightString,'left':c.drawString,'mid':c.drawCentredString}[align](x,H-y,t)
def para(x,y,t,w,size=10.7,gap=14.9,color=body,font='R',end=None):
    for a in simpleSplit(t,font,size,w):
        text(x,y,a,size,font,color)
        y+=gap
    if end and y-gap>end:print('overflow',page,y-gap,end,t[:48])
    return y
def mark(x,y,r,color,hollow=False):
    c.setLineWidth(1.2);c.setFillColor(HexColor(white if hollow else color));c.setStrokeColor(HexColor(color))
    c.circle(x,H-y,r,fill=1,stroke=1)
page=0
def start(section,title,deck):
    global page
    if page:c.showPage()
    page+=1
    rect(0,0,W,5,teal);text(36,31,'PGM   /   DENSE-SCALING-1',9,'B',teal)
    text(604,31,section.upper(),9,'B',gray,'right');rule(36,43,604)
    text(36,83,title,24.5,'S',navy,width=568)
    para(36,108,deck,565,11,15,gray,end=140)
    rule(36,799,604);text(36,817,'FIELD MARSHAL REVIEW     /     12 DEC 2026     /     FROZEN  bee28dc',8.1,'B',gray)
    text(604,817,f'{page:02}    /    07',8.4,'M',gray,'right')
def block(y,heading,value,end,col=teal):
    text(36,y,heading,13,'B',col)
    para(36,y+20,value,565,10.5,14.8,end=end)
def grid(y,header,items,widths,height=19,fs=9,left=(0,),colors=None,groups=0):
    assert sum(widths)==568,sum(widths)
    for i,row in enumerate([header]+items):
        fill=navy if not i else (light if (i-1)%2==0 else white)
        rect(36,y,568,height,fill);x=36
        if i>1 and groups and (i-1)%groups==0: rule(36,y,604,color=gray,th=.8)
        for j,(t,w) in enumerate(zip(row,widths,strict=True)):
            clr=white if not i else (colors(i-1,j) if colors else body)
            align='left' if j in left else 'right'
            text(x+6 if align=='left' else x+w-6,y+height*.68,t,fs if i else fs-.2,
                'B' if not i or j==0 else 'R',clr,align,w-10)
            x+=w
        y+=height
    rule(36,y,604);return y

start('Decision',copy['title'],copy['deck'])
for i,(val,key,desc) in enumerate([(f"{A['automatic']} / 24",'Current engine','verified full requests'),
        (f"{A['coordinates']:,}",'Certified coordinates','of 3,632 requested'),
        (f"{B['automatic']} / 24",'Preceding engine',f"{B['coordinates']:,} coordinates verified")]):
    x=36+i*192
    rect(x,152,184,91,pale if i<2 else light)
    text(x+12,172,key.upper(),8.7,'B',teal if i<2 else gray)
    text(x+12,206,val,24,'B',navy);text(x+12,229,desc,9.6,'R',gray)
text(36,275,'Coverage at the original request limits',13,'B',navy)
text(604,275,'Each cell covers both keys',9.5,'R',gray,'right')
data=[]
for v in S['series']:
    data.append([str(v['strength'])+'  /  '+v['scope']]+[str(v['field_'+str(n)])+' / 2' for n in (32,64,128)]+
                [('Through '+str(v['prefix_through'])) if v['prefix_through'] else 'No prefix'])
grid(288,['Strength and scope','32 sites','64 sites','128 sites','Verified series'],data,[158,85,85,90,150],22,10,colors=lambda i,j: (teal if data[i][j]=='2 / 2' else orange) if 1<=j<=3 else body)
para(36,417,copy['coverage'],564,10.2,14,gray,end=452)
block(483,'What accounts for growth',copy['finding'],561)
block(585,'Where certification stops',copy['ceiling'],659,orange)
rect(36,681,568,102,navy);text(50,701,'ONE NEXT TEST',9,'B','#87DFCD')
para(50,722,copy['next'],538,10.6,14,white,end=774)
start('Work and memory','The cost of one checked answer',copy['work_deck'])
def graph(x,y,w,h,scope,kind):
    text(x,y,scope,10,'B',gray)
    y+=17
    if kind=='core':
        ticks=[1,2,4,8,16,32,64];fn=lambda u:math.log2(u)/6;unit=1e9
    else:
        ticks=[0,150,300,450,600,750]
        peak=max(col(rows,'tree_bytes'))/2**20
        if peak>1000:ticks=[0,600,1200,1800,2400,3000,3600]
        fn=lambda u:u/ticks[-1];unit=2**20
    def yy(u):return y+h-h*fn(u)
    for v in ticks:
        rule(x+29,yy(v),x+w-5,color=line,th=.5);text(x+22,yy(v)+3,str(v),7.9,'R',gray,'right')
    g=[(a,t) for a in 'AB' for t in ['75','80']]
    for j,n in enumerate((32,64,128)):
        text(x+49+j*(w-78)/2,y+h+16,n,9,'B',gray,'mid')
    for arm in (['current'] if kind=='core' else ['current','previous']):
        for p,(key,t) in enumerate(g):
            color=([teal,orange,blue,rust][p] if kind=='core' else teal if arm=='current' else gray)
            last=None
            for j,n in enumerate((32,64,128)):
                r=lookup[n,key,t,scope,arm]; val=num(r.get('core' if kind=='core' else 'tree_bytes'))
                if val is None or val<=0:last=None;continue
                xx=x+49+j*(w-78)/2+(p-1.5)*7
                y0=yy(val/unit)
                if last and (kind!='core' or status(r)):rule(*last,xx,y0,color,1.15 if kind=='core' else .6)
                mark(xx,y0,3 if kind=='core' else 2,color,not status(r) if kind=='core' else arm=='previous')
                last=(xx,y0) if status(r) or kind!='core' else None
text(36,163,'A    Core products per request',12,'B',navy);text(604,163,'Billions, logarithmic scale',9,'R',gray,'right')
for j,s in enumerate(('SINGLE','ALL')):graph(36+j*292,185,274,133,s,'core')
for p,label in enumerate(('A · 75','A · 80','B · 75','B · 80')):
    mark(42+65*p,378,2.6,[teal,orange,blue,rust][p]);text(51+65*p,381,label,8.7,'R',body)
text(604,381,'Solid = certified     Open = spent prefix',8.8,'R',gray,'right')
para(36,404,copy['fig1'],565,10,14,end=438)
text(36,469,'B    Peak sampled process-tree RSS',12,'B',navy);text(604,469,'MiB, all attempts included',9,'R',gray,'right')
for j,s in enumerate(('SINGLE','ALL')):graph(36+j*292,493,274,120,s,'rss')
mark(42,669,2.6,teal);text(51,672,'Current',9,'R',body);mark(118,669,2.6,gray,True);text(127,672,'Preceding',9,'R',body)
text(604,672,'Horizontal axis in both plots is the site count',8.8,'R',gray,'right')
para(36,694,copy['fig2'],565,10,14,end=733)
rule(36,744,604);para(36,762,'The memory ceiling was 3,072 MiB. These are maxima of aggregate samples, with up to 8 ms nominal sleep between probes. Brief peaks can escape capture and shared pages can be counted more than once.',564,9.6,13,gray,end=790)

start('Structural test','Can structure rank the harder question?',copy['proxy_deck'])
text(36,160,'Matched strengths on the same key',12.5,'B',navy)
text(604,160,'Counts in units of 1,024 observations',9,'R',gray,'right')
def look(v):return fmt(v,0,1024)
def which(x):return {'-1':'80','1':'75','0':'Tie','':'—'}[x]
data=[]
for t in tests:
    a,b=pos[t['slot75']],pos[t['slot80']]
    data.append([t['n']+' · '+t['key'],t['scope'],fmt(a.get('margin'),4),fmt(b.get('margin'),4),
        look(t['M_star75'])+' / '+look(t['M_star80']),look(t['attained75'])+' / '+look(t['attained80']),
        which(t['predicted']),which(t['observed'])+('*' if not match(t['verified_pair']) and t['observed'] else '')])
grid(174,['n · key','Scope','m at 75','m at 80','Pred. 75 / 80','Actual 75 / 80','Costlier, pred.','Observed'],data,
     [55,58,62,62,84,91,86,70],18,9.35,(0,1),groups=4)
para(36,428,'Rank uses core products including burn. An em dash means there was no verified look or no supported comparison. An asterisk marks an ordering supported only by a censored lower bound.',565,9.5,13,gray,end=457)
block(487,'What the proxy measures','With checked margin m, use η = 8m / (1 + 8m). For every requested label, add ¼ to the support debit to get c. Take the largest (1 + 2c)ℓ / (2εη) and round up to one of 16 fixed looks. This prices a possible stop after paying construction. It ignores dispersion, endpoint rounding and normalization.',552)
block(579,'Where the approximation fails',copy['proxy_miss'],659,orange)
block(689,'Why the comparison is limited',copy['proxy_scope'],777)

start('Cost anatomy',copy['detail_title'],copy['detail_deck'])
text(36,162,'Current engine at 128 sites',12.5,'B',navy)
text(604,162,'Each row is a separate cold request',9,'R',gray,'right')
def prefixval(x):
    if status(x):return count(x['M'])
    if x.get('M'):return count(x['M'])+'+'
    return '—'
def label(x):
    if status(x):return 'Verified'
    if x.get('field_reason')=='no positive gap':return 'Gap refused'
    if x.get('field_reason')=='local penalties alone':return 'Edge debit'
    if x.get('M'):return 'Censored'
    if x.get('field_reason'):return 'Refusal'
    if x.get('outcome')=='DEADLINE':return 'Deadline'
    return 'Unknown'
data=[]
for x in sub(current,128):
    data.append([x['key']+' · '+x['strength'],x['scope'],fmt(x.get('opening_s')),fmt(x.get('available_s')),
        fmt(x.get('margin'),4),prefixval(x),fmt(x.get('last_look_radius'),5),label(x)])
grid(175,['Key · s','Scope','Open s','Window s','m','Snapshots','Last radius','Field result'],data,
    [58,66,55,65,63,85,80,96],20,9.4,(0,1,7),lambda i,j:teal if j==7 and data[i][j]=='Verified' else orange if j==7 else body,groups=4)
para(36,375,'Open prices 256 observations with one cubic dimension term and no burn. Window is 90% of remaining planner time. A plus marks completed observations before interruption. A radius is for the last retained look.',565,9.5,13,gray,end=410)
block(433,'A change in construction at 128 sites',copy['detail1'],521)
rect(36,541,568,89,light)
text(50,562,'CORE BINARY64 LANE PRODUCTS',9,'B',teal)
text(50,588,'4nU + (36n² + 16kn)M',16,'B',navy)
para(258,562,'U counts burn updates, M counts snapshots and k counts target sites. A snapshot needs 8n updates, all n conditionals and 4k corrections. A SINGLE query still pays for every site.',331,10,14,end=620)
text(50,612,'n = number of sites',9.8,'R',gray)
block(660,'How much the rounded starting bound costs',copy['detail2'],731)
para(36,755,copy['detail3'],565,9.8,13.2,gray,end=784)

start('Paired ledger','Every scheduled question',copy['pair_deck'])
data=[]
for x in current:
    b=lookup[int(x['n']),x['key'],x['strength'],x['scope'],'previous']
    data.append([x['n']+' '+x['key']+x['strength'],x['scope'],x['slot']+'/'+b['slot'],label(x),
                 fmt(x.get('core'),2,1e9),fmt(x.get('cold_s')),fmt(b.get('cold_s')),
                 fmt(x.get('tree_bytes'),0,2**20),fmt(b.get('tree_bytes'),0,2**20),fmt(x.get('audit_s'))])
grid(154,['n  Key','Scope','IDs','Current','G prod.','New s','Old s','New MiB','Old MiB','Audit s'],
    data,[67,54,53,78,58,48,48,55,55,52],19.6,9.4,(0,1,2,3),
    lambda i,j:(teal if data[i][3]=='Verified' else orange) if j==3 else body,8)
para(36,668,'IDs give the current and preceding journal slots, in that order. New and old seconds are cold times. MiB are sampled peak tree RSS. Audit seconds refer to the current answer only. All receipts and both audit clocks appear in calls.csv.',565,9.5,13,gray,end=705)
block(731,'Comparability',copy['pair_note'],785)

start('Audit and limits','What was independently checked','The score requires a verified original marginal, a clean process exit and both time limits. Each extra receipt audit has its own 180-second, 3 GiB envelope.')
block(161,'Before release of the draw',copy['validation'],245)
block(272,'Request-wide risk',copy['risk'],357)
block(386,'The verification boundary',copy['trust'],479)
text(36,511,'Elapsed cost, including every failed request',12.5,'B',navy)
data=[]
for name,s in [('Current',A),('Preceding',B)]:
    data.append([name,fmt(s['owned_s']),fmt(s['cold_s']),fmt(s['cpu_s']),fmt(s['audit_s']),fmt(s['acquisition_plus_audit_s'])])
grid(525,['Arm','Owned s','Cold s','Child CPU s','Audit s','Cold + audit s'],data,[95,88,90,97,86,112],22,10)
para(36,611,copy['clocks'],565,9.7,13,gray,end=654)
block(682,'Independent review',copy['replay'],743)
text(36,766,'Freeze     bee28dc8e226cccbd1d9ac6dfff0429e48539960',8.5,'M',gray)
text(36,782,'Manifest   fd30872453d386da3c81eeb2a99a15fe366f5d74310098bda2b9fb48bf8dd363',8.5,'M',gray)
start('Prospective test','Can an earlier look qualify?',
    'The closest misses were the two 128-site ALL requests at strength 75. Both paid for 32,768 observations. At that checkpoint both radii were still too large.')
text(36,163,'Observed sampling prefixes',12.5,'B',navy)
text(604,163,'One full track = 49,152 observations',9.4,'R',gray,'right')
left=83; full=482
for i,slot in enumerate(('35','42')):
    v=pos[slot];y=206+i*54
    text(36,y+11,'Key '+v['key'],10,'B',navy)
    rect(left,y,full,14,light)
    rect(left,y,full*float(v['M'])/49152,14,pale)
    rect(left,y,full*2/3,14,teal)
    text(left+7,y+10,'32,768    /    radius '+fmt(v['last_look_radius'],6),9,'B',white)
    end=left+full*float(v['M'])/49152
    rule(end,y-4,end,y+18,orange,1.3)
    text(end,y-9,count(v['M']),9.5,'B',orange,'mid')
    rule(left+full,y-4,left+full,y+18,gray,1)
    text(left+full,y-9,'49,152',9,'B',gray,'mid')
para(36,299,'Dark green ends at the last evaluated look. Pale green is work completed after it. The orange line marks the interruption. The next look gives the first possible continuation cost. Success there is unknown.',565,10,14,gray,end=336)
block(363,'A tighter gap after a fixed stride',
      'A heat-bath step averages orthogonal projections. Its nonconstant eigenvalues lie between zero and 1 − m/n. After 8n steps, the gap is at least 1 − exp(−8m). A rigorously rounded lower bound would tighten the existing calculation while preserving burn, cadence, risk and the estimator.',435)
data=[['A','0.45610','0.56767','36,696','29,483','32,768'],['B','0.43754','0.54062','38,607','31,245','32,768']]
grid(457,['Key','Current gap','Proposed bound','Old proxy','New proxy','New look'],data,
     [53,92,126,96,96,105],22,9.9)
para(36,545,'Illustrative arithmetic only. The proxy ignores dispersion and point normalization. The refusals kept no reciprocal sums. Neither an earlier stop nor an additional answer has been observed.',565,10,14,gray,end=580)
block(615,'What would falsify the recommendation',
      'One look earlier would avoid 13.96 billion products per request against a projected 49,152. The A80 ALL proxy would still require about 78,799 observations before rounding. The actual run reached 29,312. This change is unlikely to resolve the strongest cases on its own.',692,orange)
rect(36,709,568,74,navy);text(50,728,'DECISION RULE FOR A FUTURE STUDY',9,'B','#87DFCD')
para(50,748,'Stop unless an independent proof and a paired test at the original limits preserve all 18 completions and gain at least one of the two 128-site ALL requests at strength 75. No change was implemented or run.',534,10.3,14,white,end=777)
c.showPage();c.save()
