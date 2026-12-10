"""Standalone data figures. Run after assess.py."""
from pathlib import Path
import json,sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator
from matplotlib.lines import Line2D
from matplotlib import font_manager
f=Path('/usr/share/fonts/truetype/artifacts/ibm-plex-sans')
for p in f.glob('*.ttf'):font_manager.fontManager.addfont(str(p))
INK='#142F42';GRAY='#597080';TEAL='#007D72';BLUE='#345FB3';FIRE='#BD4E2D';GOLD='#A16A04';LILAC='#8A58A6'
plt.rcParams.update({'font.family':'IBM Plex Sans' if f.exists() else 'DejaVu Sans','font.size':11,
'axes.labelcolor':GRAY,'xtick.color':GRAY,'ytick.color':GRAY,'text.color':INK,'axes.spines.top':False,
'axes.spines.right':False,'axes.spines.left':False,'axes.spines.bottom':False,'axes.grid':True,
'grid.color':'#DCE5E6','grid.linewidth':.7,'axes.axisbelow':True,'legend.frameon':False,
'xtick.major.size':0,'ytick.major.size':0,'xtick.minor.visible':False,'ytick.minor.visible':False})
D=Path(sys.argv[1]);out=D/'figures';out.mkdir(exist_ok=True)
df=pd.read_csv(D/'results.csv').set_index('id')
def row(n,arm='new',q='A',r=0):return df.loc[f'{n}-{q}-{r}-{arm}']
def ticks(a,axis,vals,labels=None):
    getattr(a,'set_'+axis+'ticks')(vals,labels or list(map(str,vals)))
def save(n):
    plt.savefig(out/(n+'.png'),dpi=210,facecolor='white');plt.close()
def marker(c,s,t,edge=None):
    return Line2D([],[],ls='',marker=s,color=c,markeredgecolor=edge or c,markersize=7,label=t)
def canvas(ylabel,xlabel,dim=(9.5,4.4)):
    fig,a=plt.subplots(figsize=dim);fig.subplots_adjust(bottom=.17,left=.11,right=.965,top=.82)
    a.set_xlabel(xlabel,labelpad=7);a.set_ylabel(ylabel,labelpad=9);return fig,a
def legend(a,marks,nc):
    a.legend(handles=marks,ncol=nc,loc='lower left',bbox_to_anchor=(-.03,1.06),columnspacing=1.2,handletextpad=.4,fontsize=10,borderaxespad=0)
def accuracy():
    fig,a=canvas('Worst reported radius','Seconds including construction and process overhead')
    a.set_xscale('log');a.set_yscale('log')
    a.set_xlim(.32,23);a.set_ylim(.0035,.106)
    ticks(a,'x',[.4,.6,1,2,3,5,10,15,20]);ticks(a,'y',[.005,.01,.02,.04,.08])
    a.axhspan(.0035,.005,color='#E0F4EF')
    a.axhline(.005,ls='--',color=TEAL,lw=1)
    a.text(7,.00416,'0.005 target',ha='center',va='center',color=TEAL,fontsize=10)
    marks=[]
    for model,label,c in [('FE64','ER 64',BLUE),('FC64','Clique 64',TEAL),('FC128','Clique 128',LILAC)]:
        r=row(model);z=json.loads((D/'raw'/f'{model}-A-0-new.json').read_text())
        xs=[r.owned-z['api_s']+h['wall_s'] for h in z['history']]
        ys=[h['radius'] for h in z['history']]
        a.plot(xs,ys,color=c,lw=2,marker='o',ms=3)
        a.scatter([r.owned],[r.radius],color=c,edgecolor='white',lw=.8,zorder=5,s=55)
        p=row(model,'response')
        if np.isfinite(p.radius):
            a.scatter(p.owned,p.radius,s=65,marker='x',color=c,linewidth=2.2)
            a.annotate('ER' if model=='FE64' else 'Clique',(p.owned,p.radius),xytext=(-9,0),textcoords='offset points',ha='right',va='center',color=c,fontsize=9)
        marks.append(Line2D([],[],color=c,marker='o',lw=2,ms=4,label=label))
    marks.append(marker(INK,'x','Accepted response, incomplete'))
    stop=[row(n,'auto') for n in ('FE64','FC64','FC128')]
    if all(s.outcome=='DEADLINE' for s in stop):
        end=np.mean([s.owned for s in stop])
        a.axvline(end,ls=':',color=FIRE,lw=1.2)
        a.text(end*.96,.078,'3 main deadlines',ha='right',color=FIRE,fontsize=9.5)
    legend(a,marks,4);save('accuracy-cost')

def scaling():
    fig,a=canvas('Cold wall time (seconds)','Binary variables in the original model')
    a.set_yscale('log');a.set_xlim(39,61);a.set_ylim(.065,37);ticks(a,'x',[40,44,48,52,56,60]);ticks(a,'y',[.1,.2,.5,1,2,5,10,20])
    a.axhline(20,ls='--',lw=1,color=GRAY)
    names=['B20','B22','B24','FB26','FB28','FB30']
    for arm,c in [('new',TEAL),('auto',FIRE)]:
        rows=[row(n,arm) for n in names]; good=[r for r in rows if r.complete]
        a.plot([r.n for r in good],[r.owned for r in good],color=c,lw=2.3,marker='o',ms=6)
        for r in rows:
            if not r.complete:a.scatter(r.n,r.owned,s=68,marker='x',color=c,lw=2)
            elif arm=='new':
                a.annotate(f'{r.owned:.2f}',(r.n,r.owned),xytext=(0,9) if r.n<52 else (10,-4) if r.n==52 else (0,-15),textcoords='offset points',ha='left' if r.n==52 else 'center',color=c,weight='bold',fontsize=10)
    for n in ['B22','B24','FB26','FB28']:
        r=row(n,'new','F');a.scatter(r.n,r.owned,s=45,marker='D',color=BLUE,edgecolor='white',lw=.5,zorder=4)
    a.text(43.5,24,'20 s inner budget',fontsize=9,color=GRAY,ha='center')
    legend(a,[marker(TEAL,'o','FM44 all'),marker(BLUE,'D','FM44 focused'),marker(FIRE,'o','Main all'),marker(FIRE,'x','Main refused')],4)
    save('scaling')
def external():
    fig,a=canvas('Maximum absolute point error','Cold wall time (seconds)')
    a.set_xscale('log');a.set_yscale('log')
    ticks(a,'x',[.05,.1,.2,.5,1,2,5,10,20]);ticks(a,'y',[1e-15,1e-13,1e-10,1e-7,1e-4,.005,1],['1e−15','1e−13','1e−10','1e−7','1e−4','0.005','1'])
    a.set_xlim(.03,24);a.set_ylim(3e-16,3)
    a.axhspan(.005,3,color='#FDF0E7')
    a.axhline(.005,ls='--',lw=1,color=FIRE)
    a.text(5,.033,'Exceeds tolerance',color=FIRE,fontsize=10)
    sub=df[(df.scope=='A')&(df.rep==0)&(df.truth==1)]
    legenditems=[]
    for arm,c,s,label in [('new',TEAL,'o','FM44'),('auto',GRAY,'P','Main'),('BP_FAST',FIRE,'D','libDAI BP'),('JTREE',BLUE,'^','libDAI JTREE')]:
        v=sub[(sub.arm==arm)&sub.worst_error.notna()]
        a.scatter(v.owned,v.worst_error,color=c,marker=s,s=43,alpha=.9,lw=.5,edgecolor='white')
        legenditems.append(marker(c,s,label))
    legend(a,legenditems,4);save('truth')
def contrast():
    fig,a=canvas('Checked mixing margin','Four-state model and graph',dim=(9.5,3.9))
    names=['C64','E64','FC64','FE64','E96'];marks=[]
    x=np.arange(len(names))
    for j,(arm,label,c) in enumerate([('identity','No fit',GRAY),('scalar','Scalar per site',BLUE),('new','Full site block',TEAL)]):
        rows=[row(n,arm)for n in names];v=[r.margin for r in rows]
        a.bar(x+(j-1)*.23,v,width=.20,color=c)
        for t,r in zip(x,rows):
            if not r.complete:a.scatter(t+(j-1)*.23,r.margin,marker='x',s=46,color=FIRE,lw=2,zorder=5)
        marks.append(marker(c,'s',label))
    a.axhline(0,color=INK,lw=.8);ticks(a,'x',x,['Clique 64','ER 64','Fresh clique 64','Fresh ER 64','ER 96'])
    a.grid(axis='x',visible=False);marks.append(marker(FIRE,'x','Missed request'));legend(a,marks,4)
    save('ablation')
accuracy();scaling();external();contrast()
