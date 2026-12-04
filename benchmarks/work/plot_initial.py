"""The unchanged engine's first curve, before expanding the operation ledger."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize


def plot(source,out):
    rows=[json.loads(s) for s in (source/'CELLS.jsonl').read_text().splitlines()]
    groups=defaultdict(list)
    for r in rows:groups[r['model']].append(r)
    plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,
                         'font.family':'DejaVu Sans','savefig.facecolor':'white'})
    fig,axes=plt.subplots(1,3,figsize=(15,4.7),layout='constrained')
    findings=[r['work']['signed'][0]['findings'] for r in rows if r['work']['signed']]
    norm=Normalize(min(findings),max(findings));cmap=plt.colormaps['viridis']
    table=[]
    for name,series in sorted(groups.items()):
        series.sort(key=lambda r:r['x']);xs=[];ys=[];gs=[]
        for r in series:
            if not r['work']['signed']:continue
            w=r['work']['signed'][0]
            recover=sum(w['executed_recovery'].values())
            xs.append(r['x']);ys.append(recover);gs.append(w['subsets'])
            table.append(dict(model=name,k=r['x'],recovery_visits=recover,global_subsets=w['subsets'],
                              complete=r['complete'],findings=w['findings']))
        if not xs:continue
        color=cmap(norm(w['findings']))
        for ax,y in zip(axes,[ys,gs,[y/x for x,y in zip(xs,ys)]]):
            ax.plot(xs,y,color=color,alpha=.65,lw=1.1,marker='.',ms=3)
    for ax in axes:
        ax.set_xscale('log',base=2);ax.set_yscale('log');ax.grid(alpha=.15)
        ax.set_xlabel('Requested variables (both states)')
    axes[0].set(title='Query recovery grows with demand',ylabel='Executed recovery visits')
    axes[1].set(title='Global evidence work remains',ylabel='Evidence subsets visited')
    axes[2].set(title='Shared work per answer variable',ylabel='Recovery visits / requested variable')
    fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=list(axes),label='Positive findings',shrink=.8)
    fig.suptitle('Accepted main • initial Promedas baseline\n279 / 279 questions completed · recovery visits are not total operations',fontsize=14)
    out.mkdir(parents=True,exist_ok=True)
    for ext in ('png','svg','pdf'):fig.savefig(out/('initial_baseline.'+ext),dpi=180)
    plt.close(fig)
    (out/'initial_baseline_data.json').write_text(json.dumps(table,indent=2)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();plot(a.source,a.out)
