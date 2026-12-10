"""Render the dated research note from the frozen evaluation and supplement."""
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfbase import pdfmetrics as fm
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from pathlib import Path
from PIL import Image
import json,sys
D=Path(sys.argv[1])
W,H=612,792
L=44;R=568
fonts=Path('/usr/share/fonts/truetype/artifacts')
for alias,file,alt in [('body','ibm-plex-sans/IBMPlexSans_400Regular','DejaVuSans'),('head','ibm-plex-sans/IBMPlexSans_700Bold','DejaVuSans-Bold'),('title','lora/Lora_700Bold','DejaVuSerif-Bold'),('mono','dm-mono/DMMono_400Regular','DejaVuSansMono')]:
    t=fonts/(file+'.ttf')
    fm.registerFont(TTFont(alias,str(t if t.exists() else Path('/usr/share/fonts/truetype/dejavu')/(alt+'.ttf'))))
fm.registerFontFamily('body',normal='body',bold='head')
ink='#142F42';teal='#00766C';gray='#486272';orange='#AD4529';pale='#E4F4F0';sand='#FFF1E5';border='#D2DFE1'
c=Canvas(sys.argv[2],pagesize=(W,H),pageCompression=1); c.setTitle('FM44  |  One conditional response, two ways to compute it'); c.setAuthor('PGM research • FM44')
def rule(y,x=L,r=R,color=border):
    c.setStrokeColor(HexColor(color));c.setLineWidth(.6);c.line(x,H-y,r,H-y)
def box(y,h,color=pale,x=L,w=524):
    c.setFillColor(HexColor(color));c.rect(x,H-y-h,w,h,fill=1,stroke=0)
def tx(x,y,s,font='body',size=10.6,col=ink,right=False):
    width=fm.stringWidth(s,font,size)
    if x+width>R+2 and not right: print('long line',s,width)
    c.setFillColor(HexColor(col));c.setFont(font,size)
    (c.drawRightString if right else c.drawString)(x,H-y,s)
def para(y,s,x=L,w=524,size=11,lead=15.3,col=ink):
    p=Paragraph(s,ParagraphStyle('plain',fontName='body',fontSize=size,leading=lead,textColor=HexColor(col),splitLongWords=True))
    h=p.wrap(w,800)[1];p.drawOn(c,x,H-y-h);return y+h
def sub(y,s):tx(L,y,s,'head',13.5,ink)
def page(n,tag,t,lead):
    global N
    N=n
    tx(L,36,'PGM   /   FM44     +     PEARL MEETS HINTON','mono',8.6,teal)
    tx(R,36,tag.upper(),'mono',8.6,gray,True);rule(48)
    tx(L,84,t,'title',23.3)
    end=para(99,lead,size=11.5,lead=15.7,col=gray)
    if end>150:print('header',n,end)
def done(y):
    print('page',N,'end',round(y))
    if y>740:print('OVERFLOW')
    rule(748);tx(L,764,'10 DEC 2026     /     RESEARCH ONLY     /     FREEZE  ed8d7f8','mono',8.2,gray)
    tx(R,764,'%02d   /   06'%N,'mono',8.4,teal,True);c.showPage()
def table(y,xs,headers,data,h=23,size=10.2,em=()):
    box(y,22,ink)
    for x,col in zip(xs,headers):tx(x,y+15,col,'head',9.3,'#FFFFFF')
    y+=22
    for i,row in enumerate(data):
        if i%2==0:box(y,h,'#F2F6F7')
        for j,(x,nextx,v) in enumerate(zip(xs,xs[1:]+[R],row)):
            f='head' if j in em else 'body'
            if fm.stringWidth(v,f,size)>nextx-x-3:print('cell',N,v,nextx-x)
            tx(x,y+.67*h,v,f,size,teal if j in em else ink)
        y+=h
    rule(y);return y
def plot(y,name):
    p=D/'figures'/(name+'.png');a,b=Image.open(p).size;h=b*528/a
    c.drawImage(str(p),L-2,H-y-h,528,h);return y+h
def note(y,s):return para(y,s,size=9.3,lead=12.4,col=gray)
def call(y,s,warning=False):
    p=Paragraph(s,ParagraphStyle('call',fontName='body',fontSize=10.9,textColor=HexColor(ink),leading=15))
    h=p.wrap(494,500)[1];box(y,h+22,sand if warning else pale)
    p.drawOn(c,L+15,H-y-h-10);return y+h+22

page(1,'Research decision','Dense inference through conditional averages',
     'A fitted representation made previously unresolved four-state cliques answerable. An alternative way to sum those conditional probabilities made strong binary models practical through 60 variables.')
rule(154)
for x,v,l in [(44,'48 / 57','FM44 completed calls'),(227,'23 / 57','Accepted main'),(393,'29 gains, 4 losses','Paired against main')]:
    tx(x,189,v,'head',22 if x<390 else 19,teal if x!=227 else ink);tx(x,207,l,'body',10,gray)
rule(222)
y=para(238,'<b>Recommendation to the Field Marshal.</b> Advance both computations to a preserving integration trial. Keep the existing routes available. FM44 alone loses four cases on which the public engine already succeeds.')
sub(y+28,'What changed for the user')
y=table(y+40,[52,225,318,416],['Request group','FM44','Main','Interpretation'],[
    ['Previously examined calls','25 / 31','19 / 31','10 gains, 4 losses'],
    ['Fresh calls','23 / 26','4 / 26','19 gains, 0 losses'],
    ['Distinct model and scope pairs','42 / 51','22 / 51','First run only']],h=25,em=(1,))
y=note(y+8,'The panel contains 38 models, 13 additional focused questions and six repeated calls. Fresh inputs use held-out seeds. The design targets specific mechanisms and cannot estimate a deployment-wide success rate.')
sub(y+27,'Two results worth following up')
y=para(y+37,'<b>Dense four-state graphs.</b> On two exposed 64-variable anchors and two fresh counterparts, all eight full-query trials completed within 3.70 seconds. Each returned 256 coordinates at tolerance 0.005 and total risk 1 in 1,000,000 under the stated assumptions. Neither public main nor the dedicated response comparator completed any of those eight trials.')
y=para(y+9,'<b>Strong binary interactions.</b> The three specified 48-variable full queries took 0.296–0.313 seconds on the first run. Those are 31.1×, 34.1× and 56.5× improvements over the fastest completed accepted comparison for each request. All three have exact integer references.')
y=call(y+18,'<b>Where to draw the line.</b> Large four-state answers rest on a probability theorem with explicit assumptions. All 21 deterministic completions now have exact checks, including one added after the trial. The 60-variable result still requires exponential work.',True)
done(y)
page(2,'01   /   Confidence','Changing the proof changes answerability',
     'The physical chain still samples the original factors. Fitting a better auxiliary Gaussian representation improves the lower bound on its mixing rate, so fewer observed responses can suffice.')
y=plot(145,'accuracy-cost')
y=note(y+1,'Fresh full queries, stream 0. Curves show the worst endpoint radius at local checkpoints, charging all non-solver process overhead at each point. Crosses show final midpoint half-widths for the accepted response. Its 128-variable run refused without a radius. The dotted line marks three public deadlines at 19.41–19.43 s. Both axes use log scales.')
sub(y+23,'Both streams cleared the original target')
y=table(y+34,[52,175,274,389],['64 variables','FM44 wall, s','FM44 radius','Prior response width ÷ 2'],[
['Exposed clique','3.30 / 3.34','0.00478 / 0.00479','0.02345 / 0.02790'],
['Exposed ER','3.70 / 3.26','0.00435 / 0.00436','0.00726 / 0.00725'],
['Fresh clique','2.86 / 2.73','0.00473 / 0.00473','0.01976 / 0.01978'],
['Fresh ER','3.02 / 2.92','0.00475 / 0.00475','0.03392 / 0.02854']],h=21.6,em=(1,))
y=note(y+6,'ER uses edge probability ½. Both families use the repository’s centered random tables at coupling ½ divided by the square root of mean degree. The accepted response ran for roughly 18.7 seconds each time and published zero coordinates on these requests.')
y=para(y+13,'<b>Scaling and focus.</b> The fresh 96-variable ER and 128-variable clique finished in 5.75 and 15.66 seconds. The latter used 96.3 MiB and spent 1.64 seconds on construction. On the fresh 64-variable clique, asking for four variables cut the first run to 1.54 seconds. All variables still participated in the chain.')
done(y)
page(3,'02   /   Mechanism','A representation the checker can reject',
     'The optimizer is free to be wrong. Its only output that matters for validity is a pair of candidate matrix factors. A separate integer calculation determines whether they prove a useful gap.')
y=plot(146,'ablation')
y=note(y+1,'Stream 0, full queries. Each group uses the same observation rule. A positive margin is sufficient for the mixing proof. A very small positive margin can still be too expensive. The full fit completed 5/5, the scalar fit 4/5 and the unfitted version 1/5.')
sub(y+25,'Why the fit is legal')
y=para(y+35,'Write each state as a one-hot vector. A quadratic term involving only one region is just another local energy table. Add such terms to the interaction matrix and subtract their exact local effect. Every model weight remains unchanged. Fit these free blocks to reduce spectral width, then bound the worst separation of any two states in the checked geometry.')
y=para(y+10,'An auxiliary Gaussian makes the regions conditionally independent. The diameter bound makes its negative log density strongly convex. A variance decomposition then bounds the mixing gap by at least the checked margin divided by the number of regions. The sampler needs no Gaussian simulation.')
sub(y+25,'How the bound becomes an answer')
y=para(y+35,'At each visit, sum the conditional probabilities for the requested state. A dependence-corrected product test gives a lower bound from a shifted harmonic mean. Apply it again to the complement. The code charges burn-in, both directions, every queried coordinate, all shifts and every allowed checkpoint. It publishes normalized points only when the full query fits.')
y=note(y+10,'A single shift also completed 5/5. THEORY.md gives the proof and a counterexample to independent betting.')
y=call(y+12,'<b>Same samples, different intervals.</b> On four replayed paths, FM44 cut the worst half-width by 30.5–37.9% versus the earlier response formula with the same gap and risk. Only FM44 cleared 0.005 at those counts. This post-trial check measures interval width at FM44’s stops.')
done(y)
page(4,'03   /   Deterministic sums','A billion assignments in under 15 seconds',
     'In these signed binary graphs, fixing a small vertex cover leaves independent variables. Two tables store each half’s effect on the remaining conditional distributions. The kernel combines those tables in tiles.')
y=plot(143,'scaling')
y=note(y+1,'All-state queries on the dense signed ladder, first calls. Models through 48 variables are FM41 fixtures. Larger inputs are fresh. Crosses denote refusals. For focused calls, the global normalizer uses the same cover assignments while only two leaf responses are recovered.')
sub(y+24,'The fastest completed accepted comparison on each 48-variable request')
y=table(y+35,[52,192,285,382,466],['Model','FM44','Accepted','Speedup','Exact error¹'],[
    ['FM41 bipartite','0.313 s','9.721 s','31.1×','4.49e−13'],
    ['FM41 odd cycle','0.301 s','10.263 s','34.1×','4.38e−13'],
    ['Fresh bipartite','0.296 s','16.723 s','56.5×','4.49e−13']],h=22,em=(3,))
y=note(y+6,'¹ Maximum absolute FM44 point error versus the integer reference. Comparisons include startup. There is no speed ratio for a refused request. Timings are observations on shared hardware.')
y=para(y+13,'<b>The cost still grows exponentially.</b> The 60-variable run used two 32,768-row tables, about 4.0 million feature cells and 75.0 MiB. It visited 1,073,741,824 assignments in 14.976 seconds. A separate eight-core integer check took 103.05 seconds. All 120 intervals contained truth, with worst point error 4.52e−13 or less.')
done(y)
page(5,'04   /   Independent checks','Fast estimates can be far from the answer',
     'libDAI belief propagation was often quickest. On the 14 original reference models it converged 13 times. Eight of those estimates missed the requested absolute tolerance.')
y=plot(143,'truth')
y=note(y+1,'One point per returned estimate, full query and first run, using only the original exact references. Missing and nonconverged results have no measured error. The later 60-variable check is separate. Both axes use logarithmic spacing. JTREE and BP are empirical comparators here.')
sub(y+23,'One external success and four clear losses')
y=para(y+33,'On UAI DBN_11, a 40-variable complete bipartite model, FM44 returned all 80 coordinates in 0.107 seconds versus 1.100 seconds for public main. Its maximum error was 4.40e−13 or less. JTREE took 6.33 seconds and agreed closely. BP took 0.057 seconds but missed by as much as 0.881.')
y=para(y+10,'On Grids_11, Grids_14, CSP_11 and Segmentation_11, the candidate rejected the proposed Gram factors at the numerical range guard. Main completed all four. These are exposed tuning benchmarks. The refusals say nothing about the true mixing rates.')
sub(y+25,'Strong pairs can be handled when the remaining links are weak')
y=para(y+35,'The fresh three-state matching models include evidence. Exact joint updates within matched pairs completed the milder 60- and 90-variable versions in 0.62 and 1.84 seconds. Singleton updates refused both. With twice the relative cross-edge variation, both joint runs also refused. Both generic coupling-2 controls failed spectral admission.')
done(y)
page(6,'05   /   Review boundary','What has been established',
     'This is a research handoff for independent review. The candidate sits outside the public dispatch path. The production and existing test trees match the accepted checkpoint.')
sub(162,'Checks and open proof obligations')
y=para(174,'<b>237 scheduled processes.</b> The evidence includes model and evidence hashes, original variable inventories, raw outputs, fitted witnesses, time and memory receipts, all failures, and a recomputed results table. The 43 focused tests include an independent 15,000-step replay and adversarial examples.')
y=para(y+10,'<b>Exact references.</b> The original audit checked 1,430 candidate coordinate instances. A later exact integer calculation checked 120 more on the 60-variable stress case. Combined, 1,472 deterministic and 78 probabilistic coordinates were checked. Every corresponding interval contained its reference. This tally includes repeated calls.')
y=para(y+10,'<b>Large probabilistic cases.</b> All 39 completed probabilistic records, including ablations, passed algebraic replay given the supplied statistics. The proof assumes independent random bits, standard strict binary64 arithmetic and correct input conversion. Reproducible pseudorandom seeds do not establish a one-in-a-million tail empirically. No exact large-clique truth is claimed.')
sub(y+26,'How to read the clock')
y=para(y+36,'One fresh process per inference call, pinned to one CPU, with different jobs running concurrently. Construction, computation, saved witnesses and exit are charged. One-time compiler setup is separate. Peak memory uses sampled process-tree RSS and available high-water marks. There was no training or inference reuse. Ten public calls recorded a timeout kill during a quotient attempt. The full-budget response comparisons ran separately.')
y=table(y+15,[52,198,307,416],['Contract','Inner / outer','Memory','Total request risk'],[
    ['Dense probabilistic','19.5 / 20 s','3 GiB','1 in 1,000,000'],
    ['Signed deterministic','20 / 22 s','3 GiB','Zero']],h=22)
y=note(y+7,'Each requested state must be within 0.005. On probabilistic requests a deterministic answer is also eligible. Public main permits coordinate-wise points with a simplex-feasible box. FM44 additionally normalizes its points.')
y=call(y+13,'<b>Next research question.</b> Can the planner choose regions using predicted work per unit of proved mixing margin, while reserving enough time for the established route if the proposal fails? The four UAI losses make preservation a concrete test.')
y=note(y+12,'The repository handoff includes the derivations, worked examples and primary literature in THEORY.md. The accepted parent is 6ced880. The evaluation freeze is ed8d7f8. The Field Marshal retains acceptance authority.')
done(y)
c.save()
