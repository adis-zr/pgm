"""R1 and matched stress charts from retained logs."""
from pathlib import Path
import pandas as pd, numpy as np,json,sys
import matplotlib as mpl
mpl.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.ticker import FixedLocator,FixedFormatter
from matplotlib.colors import ListedColormap
D=Path(sys.argv[1]);S=Path(sys.argv[2]);P=D/'figures';P.mkdir(exist_ok=True)
ink='#15364C';teal='#007767';dark='#004B4B';sand='#C35625';gray='#577183';blue='#426DAC';pale='#B6DDD5'
plt.rcParams.update({'font.size':9,'axes.titlesize':10,'axes.titleweight':'bold','font.family':'DejaVu Sans',
    'text.color':ink,'axes.labelcolor':gray,'xtick.color':gray,'ytick.color':gray,'axes.edgecolor':'#C8D8DF',
    'axes.spines.top':False,'axes.spines.right':False,'axes.labelsize':9,'xtick.labelsize':8,'ytick.labelsize':8,
    'axes.grid':True,'axes.axisbelow':True,'grid.alpha':.6,'grid.color':'#DFE8EB','axes.titlepad':10,'lines.linewidth':2})
def finish(fig,name):
    fig.savefig(P/(name+'.png'),dpi=230,facecolor='white')
    plt.close(fig)
d=pd.read_csv(D/'results.csv').set_index('id')
def row(name,a='fm45'):return d.loc[name+'-A-0-'+a]
def raw(name,a='fm45'):return json.loads((D/'raw'/(name+'-A-0-'+a+'.json')).read_text())
fig,axes=plt.subplots(1,2,figsize=(8,3.0));fig.subplots_adjust(left=.09,right=.977,bottom=.19,top=.81,wspace=.29)
for ax,key,title in zip(axes,['QC64s75','QE64s70'],['Clique  ·  scale 0.75','Random graph  ·  scale 0.70']):
    for a,col,label in [('noFit',sand,'No block fit'),('fm45',teal,'Fitted')]:
        r=row(key,a);h=raw(key,a)['history']
        x=[v['wall_s']+r.owned-r.api for v in h];y=[v['radius'] for v in h]
        ax.plot(x,y,color=col,label=label,marker='.',markersize=5)
        ax.plot(x[-1],y[-1],color=col,marker='o' if r.complete else 'X',ms=6)
    ax.axhline(.005,color=ink,ls='--',lw=1.2);ax.set_yscale('log');ax.set_ylim(.0035,.12)
    ax.set_yticks([.005,.01,.02,.05,.1],['.005','.010','.020','.050','.100']);ax.minorticks_off()
    ax.set_xlabel('Elapsed seconds');ax.set_xlim(0,20);ax.set_title(title,loc='left')
    ax.legend(fontsize=8,loc='upper right',frameon=False)
axes[0].set_ylabel('Worst endpoint radius')
finish(fig,'accuracy')
fig,axes=plt.subplots(1,2,figsize=(8,3.1),gridspec_kw={'width_ratios':[1.04,1]})
fig.subplots_adjust(left=.12,right=.98,bottom=.17,top=.815,wspace=.47)
ax=axes[0];keys=['QC64s50','QC128s60','QC128s65','QC160s50','QC192s50']
ax.set_title('Four-state cliques  ·  full query',loc='left')
base=np.zeros(len(keys))
for j,(col,label) in enumerate([(pale,'Setup'),(teal,'Run'),(gray,'Other')]):
    vals=[(r.construct,r.stream_s+r.burn_s,r.owned-r.construct-r.burn_s-r.stream_s)[j]for r in map(row,keys)]
    ax.barh(np.arange(len(keys)),vals,left=base,height=.62,color=col,label=label);base+=vals
for i,x in enumerate(base):ax.text(x+.28,i,f'{x:.1f}',ha='left',va='center',fontsize=8)
ax.set_yticks(np.arange(len(keys)),['64 / .50','128 / .60','128 / .65','160 / .50','192 / .50'])
ax.invert_yaxis();ax.set_xlim(0,20);ax.set_xlabel('Owned seconds');ax.grid(False,axis='y')
ax.legend(loc='lower left',bbox_to_anchor=(-.02,1.16),frameon=False,ncols=3,fontsize=7.6,handlelength=1.1,columnspacing=1.0)
ax=axes[1];ax.set_title('Weak binary bipartite graphs',loc='left')
xs=[44,48,52,56,60]
for a,col,label,m in [('split',sand,'Split','o'),('pac',blue,'PAC','s'),('fm45',teal,'Auto','^')]:
    ax.plot(xs,[row(f'W{n}',a).owned for n in xs],label=label,color=col,marker=m,ms=5,lw=1.75,ls='--' if a=='pac' else '-')
ax.set_xlabel('Variables');ax.set_xticks(xs);ax.set_yscale('log');ax.set_ylabel('Owned seconds  ·  log scale')
ax.set_ylim(.105,22);ax.set_yticks([.15,.4,1,4,16],['.15','.4','1','4','16']);ax.minorticks_off()
ax.legend(loc='lower left',bbox_to_anchor=(-.02,1.16),frameon=False,ncols=3,fontsize=7.6,handlelength=1.1,columnspacing=1.0)
finish(fig,'costs')
e=pd.read_csv(S/'results.csv').set_index('id')
fig,axes=plt.subplots(1,2,figsize=(8,2.89));fig.subplots_adjust(left=.09,right=.99,bottom=.20,top=.82,wspace=.255)
for ax,a,title in zip(axes,['fm44','fm45'],['FM44','FM45']):
    cells=[[e.loc[f'L{t}{k}s{s}-A-0-{a}']for s in [50,60,70,75,80]]for t in ['C','E']for k in [1,2,3]]
    z=np.array([[int(v.complete) if v.outcome!='WIDE' else 2 for v in line]for line in cells])
    ax.grid(False);ax.imshow(z,cmap=ListedColormap(['#E6ECEE',teal,'#F7D7BE']),vmin=0,vmax=2,aspect='auto')
    for i,line in enumerate(cells):
        for j,v in enumerate(line):
            txt=f'{v.owned:.1f}s' if v.complete else ('wide' if v.outcome=='WIDE' else '–')
            ax.text(j,i,txt,fontsize=8,color='white' if v.complete else (ink if v.outcome=='WIDE' else gray),ha='center',va='center')
    for j in range(1,5):ax.axvline(j-.5,color='white',lw=1.5)
    for i in range(1,6):ax.axhline(i-.5,color='white',lw=3 if i==3 else 1.5)
    ax.set_yticks(range(6),['C1','C2','C3','E1','E2','E3']);ax.set_xticks(range(5),['0.50','0.60','0.70','0.75','0.80'])
    ax.tick_params(length=0,pad=5)
    for s in ax.spines.values():s.set_visible(False)
    ax.set_title(title+'    /    '+str((z==1).sum())+' of 30',loc='left')
    ax.set_xlabel('Degree-normalized scale')
finish(fig,'matched')

