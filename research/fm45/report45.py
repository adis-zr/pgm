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
c=Canvas(sys.argv[2],pagesize=(W,H),pageCompression=1); c.setTitle('FM45  |  How far can a better construction go?'); c.setAuthor('PGM research • FM45')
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
    tx(L,36,'PGM   /   FM45     +     ADAPTIVE INFERENCE','mono',8.6,teal)
    tx(R,36,tag.upper(),'mono',8.6,gray,True);rule(48)
    tx(L,84,t,'title',22.25)
    end=para(99,lead,size=11.5,lead=15.7,col=gray)
    if end>150:print('header',n,end)
def done(y):
    print('page',N,'end',round(y))
    if y>740:print('OVERFLOW')
    rule(748);tx(L,764,'10 DEC 2026     /     RESEARCH ONLY     /     FREEZE  29959c9','mono',8.2,gray)
    tx(R,764,'%02d   /   08'%N,'mono',8.4,teal,True);c.showPage()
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


page(1,'Research decision','How far can a better construction go?',
     'The same inference request can become tractable when the engine changes how it proves mixing, which variables it updates together, or which variables it sums out first.')
rule(146)
for x,v,l in [(44,'45 / 50','Fresh requests completed'),(228,'54 / 57','Historical requests retained or won'),(429,'0 losses','Against either prior set')]:
    tx(x,181,v,'head',22,teal);tx(x,200,l,'body',9.35,gray)
rule(216)
y=para(232,'<b>Finding.</b> FM45 increased the range of dense categorical models it could answer within 20 seconds. Across six matched four-state graphs, FM44 completed all six at scale 0.50 and none at 0.60. FM45 completed all six through 0.70. At 0.75, every matched graph failed. The larger reach comes from stronger mathematical certificates and exact local computation.')
sub(y+26,'Every requested probability must be covered')
y=table(y+37,[51,221,302,384,471],['Cohort','FM45','FM44','Public','Response'],[
    ['Historical requests','54 / 57','48 / 57','23 / 57','Subset only'],
    ['Fresh full queries','36 / 41','9 / 41','11 / 41','5 / 41'],
    ['Fresh focused queries','6 / 6','1 / 6','1 / 6','1 / 6'],
    ['Additional seeds','3 / 3','0 / 3','0 / 3','0 / 3'],
    ['Fresh total','45 / 50','10 / 50','12 / 50','6 / 50']],h=23,em=(1,))
y=note(y+7,'Historical controls come from the immutable FM44 run. The fresh cohort has 41 models, six additional scopes and three additional paths. The separate matched stress experiment on p. 2 is excluded. These selected inputs test mechanisms. Their success rate has no population interpretation.')
sub(y+25,'Where the gain came from')
y=para(y+36,'Of the 45 fresh completions, 42 used a sampled conditional response with a checked mixing bound, two used deterministic split integration and one continued through the public API. All 14 fresh requests solved by at least one control were preserved. The remaining 31 completions were unique to FM45 among these controls.')
y=call(y+15,'<b>Recommendation.</b> Advance the categorical certificate and exact query recovery to adversarial review. Change the edge error bound before investing in more fitting. The upper certificates on p. 7 rule out a fitting-only rescue on nine failed requests. Total-work minimization remains open.')
done(y)
page(2,'01  /  Replication','Six controlled paths through stronger coupling',
     'The first panel changed the random draw with scale. A second, separately specified experiment held each graph, its fields, its interaction pattern and its request seed fixed.')
y=plot(143,'matched')
y=note(y+1,'Each green cell gives cold wall seconds for all 256 requested probabilities. A dash marks no completed answer and “wide” marks an insufficient interval. C denotes a clique and E denotes an Erdős–Rényi graph with edge probability one half. Each row has a different base draw.')
sub(y+24,'What replicated')
y=para(y+35,'On 30 additional requests, FM45 completed 18, FM44 completed six, and both public auto and direct response completed zero. All six improvements at 0.60 and all six at 0.70 were paired against FM44 on identical input bytes. At 0.75, two cliques admitted a positive margin but ran out of time with radii 0.00953 and 0.01715. Four had no usable sampled plan. At 0.80 all six went to public continuation and expired.')
y=para(y+9,'<b>The exception matters.</b> A different 0.75 clique in the first panel completed in 12.93 s. Its random-graph counterpart failed. This establishes an attainable instance at 0.75. The repeated evidence supports 0.70 on these six patterns. No universal threshold follows.')
y=call(y+13,'<b>Scale convention.</b> The generator multiplies centered interaction tables by scale divided by the square root of mean degree before exponentiation and rational rounding. At scale 0.70 on a 64-site clique that multiplier is about 0.0882. Increasing graph size at fixed scale weakens individual edges.',True)
y=note(y+9,'Protocol 3b3779b was committed after the first panel and before generating these new inputs. Both experiments use engine 29959c9. Worker CPUs were pinned, with shared-host contention including some offline reference work during this supplement. Treat individual timing differences cautiously.')
done(y)
page(3,'02  /  Mechanism','A better proof buys more useful samples',
     'The sampler keeps the same conditional probabilities. A stronger lower bound on the mixing rate reduces the statistical penalty paid for dependence between observations.')
y=plot(143,'accuracy')
y=note(y+2,'First-panel full queries. The dashed line is the required radius of 0.005. Times charge process overhead at every checkpoint. Crosses are the last available snapshots. Both unfitted runs continued for about 19.4 s without reaching another checkpoint.')
sub(y+25,'Keep the signs when combining interactions')
y=para(y+37,'A strong preference for different neighboring states can create a large negative eigenvalue. FM44 paid for both ends of the spectrum. The new argument adds signed first-order contributions across the graph and charges a separate error, quadratic to leading order, for each weak edge. It then needs an upper matrix bound on just one side. Strong interactions internal to a region enter the exact local update.')
y=para(y+8,'For each region the checker adds its edge charges to one quarter of the largest squared distance between its states in the fitted geometry. Subtracting the largest total from one gives the margin <b>m</b>. With <b>b</b> regions the scan gap is at least <b>m / b</b> if m is positive. Failure to find a positive margin leaves the true mixing rate open.')
y=table(y+14,[50,201,285,375,481],['Request','FM44 m','No fit m','Fitted m','Fitted time'],[
    ['Clique 0.75','−0.3412','0.00685','0.03791','12.93 s'],
    ['Random graph 0.70','−0.2633','0.01469','0.06363','7.20 s']],h=23,em=(3,))
y=note(y+8,'Both cases failed with the coarser quadratic charge alone or with the tagged-color alternative alone. The fit changes the burn length, so these are matched requests with different trajectories. See BOCHNER.md, OSC.md and COLOR.md for the proofs, literature and numerical witnesses.')
done(y)
page(4,'03  /  Conditional computation','Answer a question about a variable you removed',
     'The engine can sum out a queried variable and keep a small table giving its conditional probability. It must preserve the correlation between the variables left at the boundary.')
sub(156,'A triangle with an exact answer')
y=para(168,'Take binary variables X, B and C. Every edge has weight 2 when its endpoints agree and 1 otherwise. X has unary weights (2, 1). B and C have equal unary weights. To remove X, calculate both possible weights given B and C, then save the fraction belonging to X = 0.')
y=table(y+12,[52,144,264,399],['B, C','X weights','P(X = 0 | B, C)','Reduced weight'],[
    ['0, 0','8 and 1','8 / 9','18'],
    ['0, 1','4 and 2','2 / 3','6'],
    ['1, 0','4 and 2','2 / 3','6'],
    ['1, 1','2 and 4','1 / 3','12']],h=22,em=(2,))
y=para(y+12,'The last column includes the surviving edge between B and C. Its sum is 42. Averaging the saved fractions with those weights gives <b>28 / 42 = 2 / 3</b>. If the engine uses the two separate marginals as though B and C were independent, it gets 299 / 441. The error of 0.01134 is more than twice the allowed radius.')
y=call(y+12,'<b>At a visit to B</b>, the sampler already knows the probabilities of both B states given C. It averages the decoder over them, producing 5 / 6 when C is zero and 4 / 9 otherwise. Only this bounded response needs to be observed. Its stationary mean is the original answer.')
sub(y+25,'A 224-variable application')
y=para(y+36,'H64 starts with a dense four-state core, attached triangles and two-boundary bridges. After two evidence assignments, the engine integrated 158 of the 222 free variables exactly. Sampling the remaining 64 sites recovered all <b>698 original coordinates in 3.75 s</b>. The focused 14-coordinate request took 1.01 s. Disabling integration left no eligible plan on H6, H32 or H64. FM44 failed on all three as well.')
y=note(y+9,'On the smaller H6 model an independent integer computation verified all 60 coordinates. Maximum point error was about 0.00051. H64 has no exact reference. EXAMPLE.md derives the example in full.')
done(y)

page(5,'04  /  Total work','When does sampling beat a deterministic sum?',
     'The controller compares the remaining cost of a binary cover sum with the predicted cost of sampling. It pays for every candidate it constructs, including the discarded ones.')
y=plot(142,'costs')
y=note(y+4,'Full first-panel requests. Left labels give sites and degree-normalized scale. Setup includes parsing, rejected candidates, proof checks and pilots. Run includes burn, updates and scoring. Other includes process, I/O and exit overhead. Right curves use independent cold calls on the same model at each size.')
sub(y+24,'The crossover is informative, and imperfect')
y=para(y+36,'On weak bipartite models the controller chose a deterministic sum at 44 variables, then sampling at 48, 52, 56 and 60. At 52, automatic execution took <b>0.37 s</b>, versus 1.10 s for forced split and 1.03 s for FM44. At 60, forcing split took 15.93 s versus 0.44 s for automatic execution. FM44 already sampled at 60 and was faster at 0.35 s. The 48-site forced split narrowly beat forced PAC, 0.346 versus 0.375 s, even though automatic selection chose PAC and finished in 0.321 s.')
y=para(y+9,'On the strong signed 48-site graph, the sampled route failed. The controller used the deterministic route in 0.42 s. Binary cover work still grows exponentially. All 1,184 checked sampled intervals on the weak models contained the corresponding forced split intervals across 11 calls.')
sub(y+25,'Where the cost model falls short')
y=para(y+36,'Across 42 fresh sampled completions, the median setup share was 17.6%. Measured burn plus streaming landed within a factor of two of the pilot forecast on 40 of 42. The median observed-to-predicted ratio was 1.16. The pilot prices the dominant remaining steps. It omits some publication costs and has no calibration guarantee. The controller cannot yet decide reliably when further planning will repay its own cost.')
y=note(y+9,'A fixed discarded pilot is separate from the final stream. A cheap cover skips pilot search. No training, amortized inference, transferred samples or reusable model-specific fit was used.')
done(y)
page(6,'05  /  Limits and preservation','Coverage improved through several routes',
     'Exact recovery, grouping and one-sided mixing each mattered on a different family. The accepted public engine remained the only successful continuation on four historical requests.')
y=table(149,[52,243,317,394,474],['Fresh full queries','FM45','FM44','Public','Response'],[
['Four-state dense','15 / 18','2 / 18','2 / 18','0 / 18'],
['Binary dense','2 / 3','0 / 3','0 / 3','0 / 3'],
['Matched ternary pairs','3 / 4','1 / 4','1 / 4','0 / 4'],
['Embedded binary triangles','4 / 4','0 / 4','1 / 4','0 / 4'],
['Dense core with attachments','3 / 3','0 / 3','1 / 3','0 / 3'],
['Hidden antiferromagnets','3 / 3','0 / 3','0 / 3','0 / 3'],
['Weak and strong bipartite','6 / 6','6 / 6','6 / 6','5 / 6']],h=19.8,em=(1,))
y=para(y+12,'<b>Regions.</b> Forty three-site regions solved the 120-site triangle model in 1.77 s including 1.29 s of setup. Singleton and FM44-style pair construction both failed. On weaker triangles at 60 sites, three-site updates took 0.67 s versus 11.58 s with singletons. On the historical Pair60 and FT60, two-site regions plus the new gap check recovered both in under 2.44 s.')
y=para(y+9,'<b>Interaction weights.</b> On A64 the tagged-color bound supplied a margin of 0.8889. The log-only certificate gave 0.0123 and stalled at radius 0.00851. The color route completed in 2.68 s and its maximum error against exact truth was 0.00086. A separate generic binary clique completed at scale 1.50, with only 1.84 s left.')
sub(y+24,'Handoff protected all four prior public-only answers')
y=table(y+35,[52,197,288,391,475],['Request','Preflight','Time left','Total','Direct public'],[
['Grids_11','0.146 s','19.264 s','3.720 s','3.404 s'],
['Grids_14','0.118 s','19.292 s','3.599 s','3.349 s'],
['CSP_11','0.074 s','19.336 s','10.647 s','9.874 s'],
['Segmentation_11','0.511 s','18.899 s','1.225 s','0.729 s']],h=19.8,em=(2,))
y=note(y+6,'Direct public is a contemporaneous rerun. The 90 ms reserve is excluded from time left. All four handoffs cost more than direct public. On the 48 historical joint completions, median FM44 time divided by FM45 time was 0.956. FB26 seed 1 and O24 focused were over 25% and 0.1 s slower. Timing comparisons span different runs.')
y=call(y+11,'<b>Unresolved.</b> Both historical scale-2 controls and FT90 failed again. The five fresh failures were three 64-site scale-2 models, the four-state random graph at 0.75 and the 60-site matching with stronger residual edges. All five exhausted continuation, consuming 97.05 s in total.',True)
done(y)
page(7,'06  /  Failure diagnosis','Nine failures rule out a better fit alone',
     'Can a more capable optimizer rescue the failed matched requests? For nine of the twelve, a matrix inequality rules out every possible fit of the current singleton log certificate.')
sub(154,'A ceiling on what fitting can achieve')
y=para(166,'The solver normally supplies a candidate matrix and proves that it is good enough. Here we reverse the question. We construct a second matrix that bounds how well <b>any</b> admissible candidate could perform, even with infinite search time and exact real arithmetic. The upper bound follows by taking a matrix inner product and charging the same local state differences used in the original proof.')
y=table(y+14,[52,206,322,448],['Matched draw','Frozen margin','Offline witness','Best possible ≤'],[
['Clique 1 at 0.75','0.021709','0.026694','0.026788'],
['Clique 2 at 0.75','0.006423','0.012392','0.012531'],
['Clique 3 at 0.75','−0.002119','0.004285','0.004491'],
['3 random at 0.75','All negative','—','−0.0065'],
['All 6 at 0.80','All negative','—','−0.0604']],h=24,em=(3,))
y=note(y+7,'The final column rounds outward. For grouped rows it bounds the best member. All calculations retain the original listed edges, one-site partition and fixed FM45 edge charges. The exact integer witnesses and rational inequalities are in DUAL.md and the dual45 evidence directory.')
sub(y+24,'What the ceiling tells us')
y=para(y+36,'<b>Nine mathematical obstructions.</b> All three random graphs at 0.75 and all six graphs at 0.80 have a strictly negative upper bound. Changing only the block fitter cannot make this particular certificate positive. Other partitions or proofs remain possible. The bound says nothing adverse about the true mixing rate.')
y=para(y+9,'<b>Three narrow openings.</b> On the three remaining cliques, a new offline fit and the upper bound place the best margin within a band narrower than 0.00021. The third clique crossed from negative to positive. This offline result changes no timed outcome.')
y=call(y+14,'<b>What if the fit were perfect?</b> Keeping the final recorded observations fixed on cliques 1 and 2, even the optimistic upper margins leave half-widths of 0.00887 and 0.01220. Both miss 0.005. A new run could change the burn, observations or number of visits, so this diagnostic applies only to the saved snapshots.',True)
done(y)
page(8,'07  /  Evidence and next decision','What the evidence can support',
     'The result supports a research advance on these inputs. The public implementation and production tests have unchanged source trees. Release qualification remains open.')
sub(154,'Exact checks and external points')
y=para(166,'Eight prespecified fresh references used independent integer elimination or hidden-label count summation. Four post-run checks added exact GMP references on three weak bipartite graphs and the strong signed graph. All <b>1,017 original coordinates on 12 fresh calls</b> were covered. Maximum point error was 0.002086. Including reused historical references gives 2,567 coordinates on 36 calls with zero interval misses and maximum error 0.003443.')
y=para(y+9,'libDAI BP_FAST returned 37 point vectors on 41 fresh full queries. Two runs failed to converge and two timed out. Of eight points with exact references, five met the tolerance. Errors reached 0.23553 on T12x12 and 0.05451 on H6. JTREE returned five accurate vectors and refused six on memory. These point computations use a decimal adapter and supply no comparable interval guarantee. Large generic values remain unverified by exact truth.')
sub(y+25,'Conditions on the guarantee')
y=para(y+37,'The bound concerns the chance of publishing any wrong requested coordinate in one request, without conditioning on completion. It assumes ideal independent execution bits, a fixed selected kernel, strict IEEE arithmetic, correct rational conversions and the stated MPFR assumptions. Fixed MT19937-64 seeds support reproducibility. They cannot establish the ideal-bits premise or measure a one-in-a-million tail.')
y=para(y+9,'Every new request used radius 0.005, risk allowance 0.000001, 19.5 s internally, 20 s externally and 3 GiB sampled process-tree RSS. Historical deterministic contracts retain zero risk and 20 / 22 s. The owner includes startup and exit. Independent algebraic replay checked 101 primary and 24 supplementary sampled certificates, conditional on the recorded statistics. Same-binary execution also reproduced eight selected paths. RSS sampling can miss spikes.')
sub(y+25,'The next experiment')
y=call(y+36,'<b>Can the second-order correction retain signs?</b> Test a tighter treatment of the edge errors on the six exposed patterns. The nine upper certificates give targets for the improvement needed. Charge the additional proof work and preserve the public continuation. Freeze before evaluating on new patterns.')
y=note(y+11,'Research branch research/fm45-adaptive-construction. Approved FM44 base a64b520. Remote main observed at 6ced880. The Field Marshal owns independent acceptance. FM43 remains on hold. See WORK.md for the cost derivation and README.md for reproduction, provenance and all recorded failures.')
done(y)
c.save()

