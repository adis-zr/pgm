"""Draw the FM38 decision report from the receipt tables, with standalone chart exports."""
import csv,json,math,sys
from pathlib import Path as P
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fonts
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
import fitz
D=P(__file__).resolve().parents[2]/'documentation/transfer38'
A=D/'analysis'; dest=P(sys.argv[1]);dest.parent.mkdir(exist_ok=True,parents=True)
def rows(k):
    with (A/(k+'.csv')).open() as f:return list(csv.DictReader(f))
grid=rows('OBSERVATORY');pres=rows('PRESERVATION');summ=json.loads((A/'SUMMARY.json').read_text())
for k,t in [('reg','Regular'),('bold','Bold'),('semi','Semibold')]:
    fonts.registerFont(TTFont(k,'/usr/share/fonts/truetype/open-sans/OpenSans-'+t+'.ttf'))
fonts.registerFont(TTFont('serif','/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf'))
fonts.registerFont(TTFont('mono','/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf'))
navy='#142E42';ink='#233D50';muted='#4D6779';teal='#00766F';bright='#1BA096';violet='#69559C';gold='#AB4D19'
pale='#E7F5F1';wash='#F2F6F8';rule='#CCDADF';white='#FFFFFF';orange='#FFF2E6'
W,H=640,840;L,R=42,598
pdf=Canvas(str(dest),pagesize=(W,H),invariant=1,pageCompression=1);pdf.setTitle('FM38  |  Transfer to binary pairwise grids');pdf.setAuthor('PGM research  |  FM38 executor')
def rect(x,y,w,h,c):
    pdf.setFillColor(HexColor(c));pdf.rect(x,H-y-h,w,h,fill=1,stroke=0)
def line(x,y,z,t,color=rule,sw=.6):
    pdf.setStrokeColor(HexColor(color));pdf.setLineWidth(sw);pdf.line(x,H-y,z,H-t)
def txt(x,y,s,size=10,font='reg',color=ink,align='left'):
    s=str(s);pdf.setFillColor(HexColor(color));pdf.setFont(font,size)
    assert all(ord(ch) in fonts.getFont(font).face.charToGlyph for ch in s),(font,s)
    width=fonts.stringWidth(s,font,size)
    if align=='right':x-=width
    if align=='center':x-=width/2
    assert x>0 and x+width<=W-8,(x,y,s,width)
    pdf.drawString(x,H-y,s)
def para(x,y,s,w=556,size=10.5,leading=15,color=ink,font='reg'):
    buf=''
    for word in s.split():
        if buf and fonts.stringWidth(buf+' '+word,font,size)>w:
            txt(x,y,buf,size,font,color);buf='';y+=leading
        buf+=(' ' if buf else '')+word
    if buf:txt(x,y,buf,size,font,color)
    return y+leading
def header(page,topic,title):
    rect(0,0,W,6,teal);txt(L,35,'PGM    /    FM38',10,'bold',teal);txt(R,35,topic.upper(),9,'semi',muted,'right')
    line(L,47,R,47);txt(L,84,title,23,'serif',navy)
    line(L,798,R,798);txt(L,817,'Synthetic grids    /    Single run per request    /    8 December 2026',8.6,'semi',muted)
    txt(R,817,f'{page:02}   /   06',8.6,'bold',muted,'right')
def section(y,title):txt(L,y,title,13,'bold',navy)
def band(y,h,label,body,color=teal,fill=pale):
    rect(L,y,R-L,h,fill);rect(L,y,3,h,color);txt(L+14,y+20,label,10.2,'bold',color)
    assert para(L+14,y+38,body,R-L-28,10,14,ink)<=y+h+5
def table(y,widths,head,items,ht=20,size=9,align=(),headsize=None):
    assert sum(widths)==R-L
    rect(L,y,R-L,ht,navy)
    for i,row in enumerate([head]+items):
        x=L
        if i and i%2==0:rect(L,y,R-L,ht,wash)
        for j,(value,width) in enumerate(zip(row,widths,strict=True)):
            f='semi' if not i or j==0 else 'reg';s=(headsize or size) if i==0 else size
            assert fonts.stringWidth(str(value),f,s)<=width-7,(i,j,value,width,fonts.stringWidth(str(value),f,s))
            right=j in align;txt(x+width-5 if right else x+5,y+ht/2+s*.35,value,s,f,white if not i else ink,'right' if right else 'left');x+=width
        y+=ht
    line(L,y,R,y);return y
def number(v):return format(int(v),',')
def dot(x,y,c,filled=True,r=3):
    pdf.setStrokeColor(HexColor(c));pdf.setLineWidth(1.25);pdf.setFillColor(HexColor(c if filled else white))
    pdf.circle(x,H-y,r,stroke=1,fill=1)
def legend(y):
    for x,col,ev in [(L, violet,'NONE'),(L+106,teal,'CUT')]:
        dot(x+4,y-3,col);txt(x+13,y,ev,8.7,'semi',col)
    dot(L+196,y-3,navy);txt(L+205,y,'ALL',8.7,'semi')
    dot(L+255,y-3,navy,False);txt(L+264,y,'FOCUSED',8.7,'semi')
    txt(R,y,'Original grid size',8.3,'reg',muted,'right')
def paired(y,height,key,ticks,ticktext,lo,hi,mode='linear'):
    legend(y);y+=37
    for ki,k in enumerate(('2','8')):
        left=L+ki*285+39;right=left+225
        txt((left+right)/2,y-12,'Coupling κ = '+k,9.4,'semi',navy,'center')
        def pos(v):
            v=math.log10(v) if mode=='log' else v
            return y+height*(hi-v)/(hi-lo)
        for t,label in zip(ticks,ticktext):
            yy=pos(t);line(left,yy,right,yy);txt(left-6,yy+3,label,8.2,'reg',muted,'right')
        for ni,shape in enumerate(('4x8','8x8','8x16')):
            x=left+37+ni*75
            txt(x,y+height+15,shape.replace('x','×'),9,'semi',ink,'center')
            for eo,ev,cc in [(-12,'NONE',violet),(12,'CUT',teal)]:
                vals=[]
                for scope in ['FOCUSED','ALL']:
                    r=next(r for r in grid if r['shape']==shape and r['kappa']==k and r['evidence']==ev and r['scope']==scope)
                    val=float(r[key])*(1000 if key=='owned_s' else 1/2**20 if key=='peak_tree_bytes' else 1)
                    vals.append(pos(val))
                line(x+eo-3.8,vals[0],x+eo+3.8,vals[1],cc,1.1)
                for j,yy in enumerate(vals):dot(x+eo+(j-.5)*7.6,yy,cc,j==1,3.1)
def finish():pdf.showPage()
header(1,'Executor decision','The grid screen passed all 24 requests')
assert para(L,113,'The unchanged public engine certified every requested coordinate at both coupling strengths. The strongest evidence of adaptation came from the largest separated grid, where asking for four variables removed most reverse work while preserving both component masses.',size=11.3,leading=16.5)<=170
for i,(v,s) in enumerate([('12 / 12','CUT requests'),('12 / 12','NONE contrasts'),('1,808','exactly checked states'),('4 / 4','Promedas controls')]):
    x=L+i*141
    txt(x,197,v,20,'bold',teal);txt(x,214,s,8.8,'semi',muted)
line(L,230,R,230)
section(258,'FOCUSED reduced recovery work on 8×16 CUT')
txt(L,277,'Both strengths used the same elimination order. The two bars count native additions and multiplications.',9.2,'reg',muted)
for i,(s,rec,total) in enumerate([('ALL',200718,259674),('FOCUSED',38439,97395)]):
    y=297+38*i;x=L+70;scale=397/259674
    txt(L,y+15,s,9,'bold',navy)
    rect(x,y,58956*scale,23,navy);rect(x+58956*scale,y,rec*scale,23,teal)
    txt(x+58956*scale/2,y+15,'58,956',9,'semi',white,'center')
    txt(x+(58956+rec/2)*scale,y+15,number(rec),9,'semi',white,'center')
    txt(x+total*scale+8,y+15,number(total),9,'bold',navy)
rect(L+70,372,8,8,navy);txt(L+84,380,'Global forward and root work',9,'semi',muted)
rect(L+269,372,8,8,teal);txt(L+283,380,'Reverse recovery',9,'semi',muted)
para(L,405,'Native totals and row visits were measured. The split follows the executed schedule and reconciles exactly. FOCUSED saved 162,279 recovery operations on each pair. All 17,596 forward rows remained.',size=10.1,leading=14.5)
section(459,'Six decisions for Field Marshal review')
table(474,[143,95,318],['Decision','Verdict','Basis'],[
('Validity','Pass','Every grid interval contained its exact rational posterior.'),
('Preservation','Pass','32,792 prior answers and guarantees matched.'),
('Public coverage','Pass','All calls met both the API and owner deadlines.'),
('Conditioning transfer','Pass','4×8 and 8×16 used less work at both strengths.'),
('Query work transfer','Pass','8×16 CUT reverse visits fell from 17,596 to 5,382.'),
('Theory scope','Conditional','Finite source and order bounds, subject to resources.')],23,9)
band(661,88,'The 8×8 grid exposed a route-selection limit','Observing the middle column made streaming affordable. The policy then chose it ahead of contraction, and arithmetic increased. At κ = 2 with ALL, native additions and multiplications rose from 140,241 to 9,290,562. A single run cannot establish a timing advantage.',gold,orange)
txt(L,775,'Local research delivery    •    No production changes    •    Acceptance belongs to the Field Marshal',9,'semi',muted)
finish()
header(2,'Coverage and work','Conditioning helped on two of three shapes')
para(L,111,'CUT observes the middle column in alternating states. NONE leaves the grid intact. FOCUSED requests both states of the top-left four variables. ALL requests both states of every free variable.',size=10.4)
section(163,'Completion by original grid size')
for i,shape in enumerate(('4x8','8x8','8x16')):
    x=L+138+i*140;txt(x+65,190,shape.replace('x','×')+'  ·  '+str([32,64,128][i])+' vertices',9,'semi',navy,'center')
    for j,ev in enumerate(['NONE','CUT']):
        y=201+j*29
        if i==0:txt(L,y+16,ev,9.5,'bold',violet if not j else teal)
        cases=[r for r in grid if r['shape']==shape and r['evidence']==ev]
        passed=sum(r['complete']=='True' and r['accuracy']=='VALIDATED' for r in cases)
        rect(x,y,129,21,rule)
        rect(x,y,129*passed/len(cases),21,violet if not j else teal)
        txt(x+64,y+14,f'{passed} / {len(cases)}',9,'bold',white,'center')
txt(L,273,'Each group contains both strengths and both query scopes. All published intervals passed exact checks.',9,'reg',muted)
section(309,'Measured native additions and multiplications')
paired(333,143,'native_ops',[1e4,1e5,1e6,1e7],['10k','100k','1M','10M'],4,7.08,'log')
para(L,548,'Logarithmic scale. Each short segment joins two scopes on identical inputs. Both kernels count executed binary64 operations. Source preparation, indexing, normalization and other host work are outside this count.',size=9.3,leading=13,color=muted)
table(593,[76,117,112,251],['Shape','NONE route','CUT route','What changed at both strengths'],[
('4×8','Stream','Stream','65,536 configurations fell to 320.'),
('8×8','Contraction','Stream','A 32-bit enumeration side split into 16 and 12.'),
('8×16','Contraction','Contraction','Peak bag size fell from 4,096 to 2,048.')],23,9)
para(L,712,'The stream enumerates assignments on the smaller side of each bipartite component. Contraction eliminates variables and propagates requested contexts backward. An assignment count and a bag visit use different units. Only actual adds and multiplies share an arithmetic unit here.',size=10.1,leading=15)
finish()
header(3,'Time and memory','All grid calls finished well inside the limits')
para(L,112,'One ordinary call per request. Ownership includes process startup, the public API, output copying and serialization, group cleanup, independent checking, hashing and the terminal receipt.',size=10.4)
section(165,'Owned time in milliseconds')
paired(189,122,'owned_s',[200,230,260,290,320],['200','230','260','290','320'],195,325)
para(L,386,'The public calls took 163–258 ms. The full owned runs took 218–319 ms. Limits were 20 seconds for the API and 22 seconds for the owner. These observations do not establish a speedup.',size=9.4,leading=13.6,color=muted)
section(452,'Peak sampled process-tree RSS in MiB')
paired(477,124,'peak_tree_bytes',[43,43.4,43.8,44.2],['43.0','43.4','43.8','44.2'],42.95,44.25)
para(L,675,'RSS uses a magnified vertical scale. The largest grid sample was 44.12 MiB against a 3,072 MiB limit. The external monitor also checked the owner-inclusive footprint. Sampling can miss short peaks.',size=9.4,leading=13.6,color=muted)
band(717,61,'How to read the clocks','Each chart shows 12 pairs of requests. Nested worker and kernel timers overlap the API clock. The ownership ledger is the end-to-end measure.')
finish()
header(4,'Ordinary public executions','The complete grid ledger')
para(L,112,'Every row is a separate complete deterministic request. The checked count is the number of published states validated against the exact original posterior. Time and memory reflect the outer owner.',size=10.2,leading=15)
arr=sorted(grid,key=lambda r:(int(r['n']),int(r['kappa']),r['evidence']=='CUT',r['scope']=='FOCUSED'))
items=[]
for r in arr:
    items.append([r['shape'].replace('x','×'),r['kappa'],r['evidence'],r['scope'].title(),'Stream' if r['route']=='stream' else 'Contract',
        number(r['validated']),number(r['native_ops']),f"{1000*float(r['owned_s']):.1f}",f"{int(r['peak_tree_bytes'])/2**20:.2f}"])
table(158,[55,27,54,64,65,59,88,75,69],['Shape','κ','Evidence','Scope','Route','Checked','Native ops','Owned ms','RSS MiB'],items,21,9,(1,5,6,7,8))
section(714,'The exact checks had ample margin')
para(L,735,'Maximum point error was about 1.70e-12 against an allowance of 0.005. Maximum interval width was below 2.94e-11. The independent check used exact rational comparisons throughout. Decimal values here are for display.',size=10.1,leading=14.3)
finish()
header(5,'Mechanism and proof','A local query still needs global mass')
para(L,111,'On 8×16 CUT, the observed column separates 64 left vertices from 56 right vertices. The query lies entirely on the left. Its marginal can cancel the right-hand partition only after proving positive mass.',size=10.7,leading=15.5)
section(163,'Executed bag visits on the separated 8×16 grid')
for r in range(8):
    for col in range(16):
        x=L+6+col*13.5;y=192+r*13.5
        if col<15:line(x,y,x+13.5,y,rule,.9)
        if r<7:line(x,y,x,y+13.5,rule,.9)
        if col==8:
            rect(x-4.5,y-4.5,9,9,gold);txt(x,y+2.4,str(r%2),6.3,'bold',white,'center')
        else:dot(x,y,teal if col<8 else violet,col<2 and r<2,3.25)
txt(L+54,308,'64 left',9,'semi',teal,'center');txt(L+169,308,'56 right',9,'semi',violet,'center')
txt(L,326,'Solid dots mark FOCUSED. Squares show evidence.',8.4,'reg',muted)
xx=291
for i,(a,b,c) in enumerate([('Work','ALL','FOCUSED'),('Left forward','9,694','9,694'),('Right forward','7,902','7,902'),('Left reverse','9,694','5,382'),('Right reverse','7,902','0'),('Numerator visits','17,596','72')]):
    y=184+24*i
    if i==0:rect(xx,y,R-xx,23,navy)
    elif i%2==0:rect(xx,y,R-xx,23,wash)
    for x,v in [(xx+6,a),(xx+196,b),(R-7,c)]:txt(x,y+15,v,9.1,'semi' if not i or x==xx+6 else 'reg',white if not i else ink,'left' if x==xx+6 else 'right')
para(L,354,'The focused reverse pass visited four numerator buckets and 17 more buckets needed to propagate context. Its 5,382 rows include 72 numerator visits and 5,310 context-only visits. The right component still contributed to the global normalizer.',size=10.4,leading=15)
section(421,'What is proved before seeing the answers')
notes=[
('Positive support','All factors have entries 1, 2 or 8. Fixing the evidence and assigning zero to every free state gives a positive mass witness. Boundary edges become unaries. Checked positive scalars cancel.'),
('Numerical scope','The prospective bound covers positive identity contraction at induced width up to 12, or stream components with each color class at most 16. The largest executed width was 11. The largest streamed color class was 16.'),
('Rounding','Dyadic inputs are exact after scaling. Disjoint factor sets bound dynamic range. Positive operations and source-mapped rounding labels give a published width below 2^(-29) under the pinned binary64 assumptions. The strict checks stay active.'),
('Execution','The theorem requires admission, real allocation headroom, successful callbacks and sufficient time. Order search, file transport, release and deadlines remain independent conditions. The input forecasts matched all 24 first routes.')]
y=447
for label,body in notes:
    txt(L,y,label,10,'bold',teal)
    y=para(L+118,y,body,438,9.8,14)+13
assert y<715,y
band(702,74,'Independent truth','Integer transfer over at most 256 states per column gave 12 positive exact partition masses. The largest occupied 699 bits. Direct raw enumeration agreed on all eight tiny cases, including every singleton numerator.')
finish()
header(6,'Preservation and handoff','The accepted Promedas results held')
para(L,111,'All four controls preserved the exact answer arrays, guarantees, query descriptors, precision and arithmetic ledgers. Historical reference intervals independently bounded every point error by less than 0.005.',size=10.3)
items=[]
for r in pres:
    items.append([r['id'],r['methods'],number(r['validated']),number(r['endpoints']),f"{math.ceil(float(r['max_error_upper'])*1e6)/1e6:.6f}",f"{float(r['owned_s']):.3f}"])
table(154,[120,96,69,103,90,78],['Control','Actions','States','Endpoints','Error bound','Owned s'],items,24,9,(2,3,4,5))
para(L,298,'A128 ALL uses the accepted FM36-R record. The other three use FM36, with A032 also matching the repair control. These references are enclosures. Of 32,792 published intervals, 16,812 contained the entire independent interval. The point check uses its farthest endpoint. No reference was tightened.',size=9.5,leading=14,color=muted)
section(374,'Ownership and charge')
items=[]
for k,display,budget in [('diagnostic','Tiny enumeration',22),('reference','Integer reference',122),('primary','Grid request',22),('preservation','Preservation',122)]:
    z=summ['arm'][k];items.append([display,z['count'],budget,number(z['count']*budget),f"{z['actual_s']:.3f}",z['debit_s']])
items.append(['Total',41,'—','2,502',f"{summ['actual_s']:.3f}",194])
table(391,[145,47,79,90,105,90],['Arm','Jobs','Cap s','Reserved s','Measured s','Debited s'],items,21,9,(1,2,3,4,5))
para(L,539,'All jobs closed naturally, including 28 nested public workers. The ledger conservatively rounds each job up and adds a second for receipt handling. The cap was 48 jobs and 3,600 seconds. No retries, amendments or unrun rows.',size=9.6,leading=14,color=muted)
band(594,99,'One follow-up for review','Test a common cost comparison between stream and contraction when both are affordable. Start with the 8×8 reversal, retain full startup, execution and publication costs, and require preservation on the frozen requests. The projected 1,020 contraction rows for 8×8 CUT have no measured counterfactual here.',gold,orange)
para(L,721,'This screen supports bounded transfer to one contrasting family. The two historical B32 references remain open. Generic dense cyclic inference, learned construction and unification remain later work.',size=10.1,leading=14.6)
txt(L,770,'Base 87178585b32a    /    Freeze a8ff3c337f4b    /    Verified FM36-R native binaries',8.4,'mono',muted)
finish();pdf.save()
with fitz.open(dest) as d:
    for page,name,top,bottom in [(0,'RECOVERY',244,438),(1,'COMPLETION',144,286),(1,'WORK',290,582),(2,'TIME',146,425),(2,'MEMORY',433,713)]:
        d[page].get_pixmap(matrix=fitz.Matrix(3,3),clip=fitz.Rect(32,top,608,bottom)).save(A/(name+'.png'))
