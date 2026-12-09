"""Render the FM40 figure book from the same archived Observatory tables."""
from pathlib import Path
import json,statistics as st,sys
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.ticker import MultipleLocator
from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.utils import ImageReader
from io import BytesIO
doc=Path(__file__).resolve().parents[2]/'documentation/generalization40'
dest=doc/'figures';dest.mkdir(exist_ok=True)
o=json.loads((doc/'analysis/OBSERVATIONS.json').read_text())
p=json.loads((doc/'analysis/PAIRS.json').read_text())
f=[x for x in o if x['arm']=='primary']
navy='#172C43';grey='#496177';teal='#006D66';rust='#AD481F';grid='#D5E0E8';bg='#F0F5F8';purple='#5C4F9C'
mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'text.color':navy,'axes.labelcolor':grey,'axes.spines.top':False,'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'xtick.color':grey,'ytick.color':navy,'xtick.major.size':0,'ytick.major.size':0})
pdf=Canvas(str(sys.argv[1]),pagesize=(864,612),invariant=1)
pdf.setTitle('PGM FM40 | Structural generalization and route choice')
def page(n,title,sub):
    fig=plt.figure(figsize=(12,8.5),facecolor='white')
    fig.text(.061,.937,'PGM    /    FM40     •     STRUCTURAL GENERALIZATION',fontsize=10.8,weight='bold',color=teal)
    fig.text(.942,.937,f'0{n}    /    03',ha='right',fontsize=10.8,weight='bold',color=grey)
    fig.text(.06,.872,title,weight='bold',fontsize=21)
    fig.text(.061,.829,sub,fontsize=11.7,color=grey)
    return fig
def finish(fig,name,foot1,foot2):
    fig.add_artist(plt.Line2D([.06,.94],[.113,.113],color=grid,lw=1,transform=fig.transFigure))
    for y,t in [(.075,foot1),(.044,foot2)]:fig.text(.061,y,t,color=grey,fontsize=10.1)
    fn=dest/(name+'.png');fig.savefig(fn,dpi=190)
    pdf.drawImage(ImageReader(str(fn)),0,0,width=864,height=612);pdf.showPage();plt.close(fig)
assert len(f)==32 and len(p)==16 and all(x['complete_pair'] for x in p)
fig=page(1,'Both routes ran. All 32 fresh requests validated.','Each cell is one ordinary call. The letter identifies the method and the number gives API time in milliseconds.')
ax=fig.add_axes([.06,.225,.88,.55]);ax.axis('off');ax.set_xlim(0,10);ax.set_ylim(-.5,8.28)
for x,lab in [(0,'Graph'),(1.95,'Edges'),(2.86,'Width*'),(4.3,'κ 2   All'),(5.83,'κ 2   Focus'),(7.36,'κ 8   All'),(8.89,'κ 8   Focus')]: ax.text(x,7.87,lab,weight='bold',color=grey,ha='left' if x==0 else 'center',fontsize=10.8)
for i,(kind,frac,m) in enumerate([('bipartite',z,m) for z in [1,3] for m in [8,12,16]]+[('odd',3,m) for m in [12,16]]):
    g=[x for x in f if (x['family'],x['p_quarters'],x['m'])==(kind,frac,m)]
    y=7-i-(.15 if i>=3 else 0)-(.15 if i>=6 else 0)
    lbl=('Odd cycle' if kind=='odd' else str(frac*25)+'% cross')+'  ·  '+str(2*m)
    for x,t in [(0,lbl),(1.95,g[0]['edges']),(2.86,g[0]['planned_width'])]:ax.text(x,y,t,ha='left' if x==0 else 'center',va='center',fontsize=10.8,weight='bold' if x==0 else 'normal')
    for q,(k,scope) in enumerate([(k,scope) for k in [2,8] for scope in ['ALL','FOCUSED']]):
        a,=[x for x in g if x['k']==k and x['scope']==scope]
        stream=a['route']=='stream';x=4.3+1.53*q
        color=rust if stream else teal
        ax.add_patch(Rectangle((x-.735,y-.43),1.47,.86,facecolor='#FBE8DB' if stream else '#E0F2ED',lw=0))
        label=('S' if stream else 'C')+f"    {a['api_s']*1000:.0f}" if a['validated_complete'] else a['status']
        ax.text(x,y,label,color=color,weight='bold',fontsize=11,ha='center',va='center')
fig.text(.06,.164,'C    Identity contraction',color=teal,weight='bold',fontsize=10.6)
fig.text(.31,.164,'S    Streaming',color=rust,weight='bold',fontsize=10.6)
fig.text(.55,.164,'928 / 928 coordinates      •      0 missing or refused',color=navy,weight='bold',fontsize=10.6)
finish(fig,'coverage','Graph labels end with the variable count. Each odd-cycle control adds one edge to the corresponding 75% graph.',
       '* Induced width of the proposed contraction order. Streaming executes no elimination order. Width 15 was confirmed on κ 8 companions.')
fig=page(2,'The dense focused choice was slower in all three runs.','Signed differences from the faster valid companion, in milliseconds. Negative values favor the ordinary call.')
for j,clock in enumerate(['api','owned']):
    ax=fig.add_axes([.265+j*.355,.216,.30,.523])
    ax.set_xlim(-30,68);ax.set_ylim(15.7,-.7)
    ax.set_xticks([-20,0,20,40,60]);ax.grid(axis='x',color=grid,lw=.7);ax.axvline(0,color=navy,lw=1)
    ax.set_yticks([]);ax.set_title(['Public API','Through checking and cleanup'][j],fontsize=11.6,weight='bold',pad=11)
    for i,r in enumerate(p):
        if i%2==0:ax.axhspan(i-.48,i+.48,color=bg,zorder=-4)
        v=1000*r['regret_'+clock+'_s'];col=rust if r['route']=='stream' else teal
        ax.plot([0,v],[i,i],color=col,lw=1.8);ax.scatter(v,i,s=35,marker='s' if r['route']=='stream' else 'o',color=col,zorder=5)
        ax.text(v+2.3 if v>=0 else v-2.3,i,f'{v:+.1f}',ha='left' if v>=0 else 'right',va='center',fontsize=9.3,color=navy)
        if not j:
            lab=f"{r['m']*2}     {25*r['p_quarters']}%     "+('All' if r['scope']=='ALL' else 'Focus')+f"     r{r['repetition']}"
            ax.text(-.065,i,lab,transform=ax.get_yaxis_transform(),ha='right',va='center',color=col,fontsize=9.5,weight='bold' if r['repetition']==1 else 'normal')
    ax.tick_params(axis='x',pad=7)
fig.text(.062,.757,'Variables  /  density  /  query  /  run',fontsize=8.8,weight='bold',color=grey)
fig.text(.061,.148,'●   Automatic contraction',color=teal,weight='bold')
fig.text(.314,.148,'■   Automatic streaming',color=rust,weight='bold')
fig.text(.58,.148,'16 complete triplets     •     0 dual-threshold alerts',weight='bold')
finish(fig,'regret','All rows use κ 8. Only the 12 first runs here count for coverage. Each of the two 32-variable focused requests has two extra runs.',
       'A separate process runs every arm, so timing varies even for the same method. An alert requires both more than 25% and more than 50 ms.')
fig=page(3,'The kernel estimates reversed the ranking.','Dense bipartite model   /   32 variables   /   192 edges   /   κ 8   /   four queried variables')
g=[x for x in o if x['sentinel'] and x['p_quarters']==3]
auto=[x for x in g if x['intended']=='automatic']
fig.text(.063,.752,'01    Kernel time',fontsize=13,weight='bold')
fig.text(.544,.752,'02    Total public API time',fontsize=13,weight='bold')
for j in range(2):
    ax=fig.add_axes([.065+j*.48,.424,.385,.26]);lim=[134,425][j];ax.set_xlim(0,lim);ax.set_ylim(-.55,2.0)
    ax.set_yticks([]);ax.grid(axis='x',color=grid,lw=.7);ax.set_axisbelow(True)
    ax.set_xlabel('Milliseconds',labelpad=6)
    ax.xaxis.set_major_locator(MultipleLocator([25,100][j]))
    for i,(arm,label,c) in enumerate([('stream','stream',rust),('native_exact','contraction',teal)]):
        r=[x for x in g if x['intended']==arm]
        quote=st.median([x[label+'_forecast_s'] if j else sum(x[label+'_forecast_'+k+'_kernel_s'] for k in ('global','recovery')) for x in auto])*1000
        times=[x['api_s' if j else 'kernel_s']*1000 for x in r];med=st.median(times)
        y=1.25-1.25*i
        ax.text(0,y+.40,label.capitalize(),weight='bold',color=c,fontsize=10.7,va='center')
        ax.text(lim,y+.40,f'{quote:.1f}  →  {med:.1f} ms',fontsize=10.6,weight='bold',ha='right',va='center')
        ax.plot([quote,med],[y,y],color=c,lw=2);ax.scatter(quote,y,facecolors='white',edgecolors=c,marker='D',s=75,lw=2,zorder=3)
        for z,t in enumerate(times):ax.scatter(t,y+.105*(z-1),s=35,color=c,zorder=4)
fig.text(.064,.319,'◇  Automatic quote (median)       ●  Each forced observation       Arrows above each row compare the quote with the observed median.',fontsize=10.2,color=grey)
fig.add_artist(Rectangle((.06,.147),.88,.124,facecolor=bg,transform=fig.transFigure,zorder=-1))
fig.text(.08,.226,'What changed when the query narrowed?',weight='bold',fontsize=11.6)
for q,arm in enumerate(['stream','native_exact']):
    vals=[next(x['ops'] for x in o if x['case']=='B16-P3-K8' and x['scope']==scope and x['intended']==arm and x['repetition']==1) for scope in ('ALL','FOCUSED')]
    fig.text(.08+.418*q,.178,('Stream' if not q else 'Contraction')+f'    {vals[0]/1e6:.2f}M  →  {vals[1]/1e6:.2f}M adds and multiplies',color=rust if not q else teal,fontsize=10.6,weight='bold')
finish(fig,'pricing','Contraction retained all 430,590 forward rows. Reverse rows fell to 237,566. Streaming retained all 65,536 configurations.',
       'The three forced observations share one model and reference. They measure this request on one host. They do not estimate a population effect.')
pdf.save()
