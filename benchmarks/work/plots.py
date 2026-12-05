"""Standalone scientific figures; every point comes from the audited work rows."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize


def rows(path):return json.loads((path/'WORK.json').read_text())


def valid(r):return r['complete'] and r['count_ledger'] and r['count_ledger']['accounting_complete']


def style():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
        'axes.spines.right':False,'axes.titleweight':'medium','savefig.facecolor':'white'})


def finish(fig,out,name):
    out.mkdir(parents=True,exist_ok=True)
    for ext in ('png','svg','pdf'):fig.savefig(out/(name+'.'+ext),dpi=190)
    plt.close(fig)


def scope(baseline,candidate,out):
    data=rows(baseline);confirm=rows(candidate);by=defaultdict(list);checks=defaultdict(list)
    for r in data:by[r['model'],r['arm']].append(r)
    for r in confirm:checks[r['model'],r['arm']].append(r)
    norm=Normalize(min(r['findings'] for r in data),max(r['findings'] for r in data));cmap=plt.colormaps['viridis']
    fig,ax=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    for (name,arm),rs in by.items():
        if arm!='BLOCK':continue
        rs.sort(key=lambda r:r['x']);color=cmap(norm(rs[0]['findings']))
        if not any(valid(r) for r in rs):continue
        x=[r['x'] for r in rs]
        y=[[r['count_ledger'][key] if valid(r) else np.nan for r in rs]
           for key in ('vm_total','vm_numerical','rational_arithmetic')]
        y.append([r['count_ledger']['vm_total']/r['x'] if valid(r) else np.nan for r in rs])
        for a,values in zip(ax.flat,y):
            a.plot(x,values,color=color,lw=1.15,alpha=.7)
            for r in rs:
                if not valid(r):a.scatter(r['x'],.04,transform=a.get_xaxis_transform(),marker='x',color=color,s=20)
        cs=sorted((r for r in checks[name,arm] if valid(r)),key=lambda r:r['x'])
        cy=[[r['count_ledger']['vm_total'] for r in cs],[r['count_ledger']['vm_numerical'] for r in cs],
            [r['count_ledger']['rational_arithmetic'] for r in cs],[r['count_ledger']['vm_total']/r['x'] for r in cs]]
        for a,values in zip(ax.flat,cy):a.scatter([r['x'] for r in cs],values,s=13,facecolors='none',edgecolors=[color],linewidths=.7)
    titles=['Whole request: Python work','Numerical execution: Python work','Exact rational arithmetic calls','Whole-request work per answer variable']
    labels=['VM instructions, all owned processes','VM instructions','Add / subtract / multiply / divide / power calls','VM instructions / requested variable']
    for a,title,label in zip(ax.flat,titles,labels):
        a.set_xscale('log',base=2);a.set_yscale('log');a.grid(alpha=.15);a.set(title=title,xlabel='Requested variables (both states)',ylabel=label)
    fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=list(ax.flat),label='Positive findings',shrink=.8)
    fig.suptitle('Promedas work baseline • fixed signed route\nLines: accepted main · circles: independent candidate confirmations · identical runtime source',fontsize=13)
    finish(fig,out,'scope_work')
    # Complete per-model small multiples retain the automatic/forced contrast.
    fig,axes=plt.subplots(7,4,figsize=(15,19),layout='constrained',sharex=False,sharey=False)
    for a,name in zip(axes.flat,sorted({r['model'] for r in data})):
        for arm,color in [('AUTO','#247a9b'),('BLOCK','#c06b37')]:
            rs=sorted(by[name,arm],key=lambda r:r['x']);xs=[r['x'] for r in rs]
            ys=[r['count_ledger']['vm_total'] if valid(r) else np.nan for r in rs]
            a.plot(xs,ys,color=color,label=arm,lw=1.2,marker='.',ms=3)
            for r in rs:
                if not valid(r):a.scatter(r['x'],.04,transform=a.get_xaxis_transform(),marker='x',color=color,s=28)
        a.set_title(name,fontsize=10);a.set_xscale('log',base=2);a.set_yscale('log');a.grid(alpha=.15)
        a.set_xlabel('Requested variables',fontsize=8);a.tick_params(labelsize=8)
    axes[0,0].legend(fontsize=8);fig.supylabel('Whole-request Python VM instructions (native arithmetic is separate)')
    fig.suptitle('Every original model • automatic and forced signed execution\nCrosses on the axis mark incomplete inference or incomplete accounting',fontsize=15)
    finish(fig,out,'all_models')


def difficulty(directory,out):
    data=[r for r in rows(directory) if r['panel']=='findings']
    fig,axes=plt.subplots(1,3,figsize=(15,4.8),layout='constrained')
    groups=defaultdict(list)
    for r in data:groups[r['scope'],r['arm']].append(r)
    for (question,arm),rs in groups.items():
        rs.sort(key=lambda r:r['x']);color='#247a9b' if question=='root' else '#c06b37';ls='-' if arm=='BLOCK' else '--'
        for a,key in zip(axes,('vm_total','vm_numerical','rational_arithmetic')):
            ys=[r['count_ledger'][key] if valid(r) else np.nan for r in rs]
            a.plot([r['x'] for r in rs],ys,color=color,ls=ls,marker='.',label=f'{question} / {arm}')
            for r in rs:
                if not valid(r):a.scatter(r['x'],.04,transform=a.get_xaxis_transform(),marker='x',color=color)
    for a,title,ylabel in zip(axes,('Whole request','Numerical execution','Rational arithmetic'),
            ('Python VM instructions','Python VM instructions','Executed rational arithmetic calls')):
        a.set(title=title,xlabel='Retained positive findings',ylabel=ylabel);a.set_yscale('log',base=2);a.grid(alpha=.15)
    axes[0].legend(fontsize=8)
    fig.suptitle('Evidence burden • controlled finding-chain prefixes of Promedus_30\nAll roots retained · derived models, not changes to evidence on the original full network',fontsize=13)
    finish(fig,out,'evidence_scaling')


def contrasts(directory,out):
    data=rows(directory);fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    models=sorted({r['parent'] for r in data if r['panel']=='coupling'});colors=dict(zip(models,plt.colormaps['tab10'].colors))
    for name in models:
        rs=sorted((r for r in data if r['parent']==name and r['panel']=='coupling' and r['scope']=='single' and r['arm']=='BLOCK'),key=lambda r:r['x'])
        axes[0,0].plot([r['x'] for r in rs],[r['count_ledger']['vm_numerical'] if valid(r) else np.nan for r in rs],marker='o',color=colors[name],label=name)
        axes[0,1].plot([r['x'] for r in rs],[r['signed_max_denominator_bits'] if valid(r) else np.nan for r in rs],marker='o',color=colors[name])
        for r in rs:
            if not valid(r):
                for a in axes[0]:a.scatter(r['x'],.04,transform=a.get_xaxis_transform(),marker='x',color=colors[name])
        for a,field,fixed in [(axes[1,0],'epsilon',dict(delta='1/1000000')),(axes[1,1],'delta',dict(epsilon='1/200'))]:
            rs=[r for r in data if r['parent']==name and r['panel']=='contract' and r['mode']=='auto' and r['arm']=='BLOCK'
                and all(r[k]==v for k,v in fixed.items())]
            from fractions import Fraction as F
            rs.sort(key=lambda r:1/F(r[field]))
            a.plot([float(1/F(r[field])) for r in rs],[r['count_ledger']['vm_numerical'] if valid(r) else np.nan for r in rs],marker='o',color=colors[name])
            for r in rs:
                if not valid(r):a.scatter(float(1/F(r[field])),.04,transform=a.get_xaxis_transform(),marker='x',color=colors[name])
    axes[0,0].set(title='Same graph, changing inhibition',xlabel='Inhibition power',ylabel='Numerical Python VM instructions')
    axes[0,1].set(title='Integer size grows despite similar visits',xlabel='Inhibition power',ylabel='Common-denominator bits')
    axes[1,0].set(title='Accuracy demand',xlabel='1 / epsilon (stricter →)',ylabel='Numerical Python VM instructions')
    axes[1,1].set(title='Confidence demand',xlabel='1 / delta (stricter →)',ylabel='Numerical Python VM instructions')
    axes[1,0].set_xscale('log');axes[1,1].set_xscale('log')
    for a in axes.flat:a.set_yscale('log');a.grid(alpha=.15)
    axes[0,0].legend(fontsize=8)
    fig.suptitle('Hidden numerical difficulty and guarantee demand\nForced signed route · four source-hash-selected models · crosses mark incomplete points',fontsize=13)
    finish(fig,out,'coupling_contracts')


def native(directory,baseline,out):
    d=rows(directory);b={(r['task'],r['arm']):r for r in rows(baseline)}
    fig,axes=plt.subplots(1,2,figsize=(12,4.8),layout='constrained')
    for arm,color in [('STRUCTURAL','#8b5ca6'),('BLOCK','#c06b37'),('AUTO','#247a9b')]:
        rs=d if arm=='STRUCTURAL' else [b[t['task'],arm] for t in d if (t['task'],arm) in b]
        good=[r for r in rs if valid(r)]
        axes[0].scatter([r['x'] for r in good],[r['count_ledger']['vm_total'] for r in good],s=20,alpha=.65,label=arm,color=color)
        axes[1].scatter([r['x'] for r in good],[r['native_operations'] for r in good],s=20,alpha=.65,label=arm,color=color)
        for r in rs:
            if not valid(r):
                if r['count_ledger'] and r['count_ledger']['accounting_complete']:
                    for a,value in zip(axes,(r['count_ledger']['vm_total'],r['native_operations'])):
                        a.scatter(r['x'],value,marker='x',color=color,s=24)
                else:
                    for a in axes:a.scatter(r['x'],.04,transform=a.get_xaxis_transform(),marker='x',color=color,s=20)
    axes[0].set_yscale('log');axes[1].set_yscale('symlog',linthresh=1)
    for a in axes:a.set_xscale('log',base=2);a.grid(alpha=.15);a.set_xlabel('Requested variables (both states)');a.legend(fontsize=8)
    axes[0].set(title='Python portion of each complete route',ylabel='Whole-request Python VM instructions')
    axes[1].set(title='Native contraction portion',ylabel='Native floating additions + multiplications')
    fig.suptitle('Forced routes • two work units, no fitted conversion\nCrosses show spent work on unsuccessful routes; missing ledgers are marked at the axis',fontsize=12)
    finish(fig,out,'native_comparison')


def overview(baseline,derived,out):
    original=[r for r in rows(baseline) if r['arm']=='BLOCK']
    controlled=[r for r in rows(derived) if r['arm']=='BLOCK' and r['panel']=='findings']
    fig,axes=plt.subplots(1,2,figsize=(12.5,4.8),layout='constrained')
    norm=Normalize(min(r['findings'] for r in original),max(r['findings'] for r in original))
    cmap=plt.colormaps['viridis']
    for model in sorted({r['model'] for r in original}):
        rs=sorted((r for r in original if r['model']==model),key=lambda r:r['x'])
        axes[0].plot([r['x'] for r in rs],[r['count_ledger']['vm_total'] if valid(r) else np.nan for r in rs],
                     color=cmap(norm(rs[0]['findings'])),lw=1.3,alpha=.8)
    for scope,color,label in [('root','#247a9b','One root'),('all','#c06b37','All variables')]:
        rs=sorted((r for r in controlled if r['scope']==scope),key=lambda r:r['x'])
        axes[1].plot([r['x'] for r in rs],[r['count_ledger']['vm_total'] if valid(r) else np.nan for r in rs],
                     color=color,marker='o',lw=1.6,label=label)
        for r in rs:
            if not valid(r):axes[1].scatter(r['x'],.04,transform=axes[1].get_xaxis_transform(),marker='x',color=color)
    axes[0].set_xscale('log',base=2)
    axes[0].set(title='Larger questions share work',xlabel='Requested variables (both states)')
    axes[1].set(title='More findings retain an exponential cost',xlabel='Retained positive findings (derived models)')
    for a in axes:a.set_yscale('log');a.grid(alpha=.15);a.set_ylabel('Whole-request Python VM instructions')
    axes[1].legend()
    fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=axes[0],label='Positive findings',shrink=.8)
    fig.suptitle('Promedas baseline • two dimensions of inference demand\nAccepted main, fixed signed route · runtime unchanged · native arithmetic and integer widths reported separately',fontsize=12)
    finish(fig,out,'baseline_overview')


def automatic_scope(baseline,candidate,out):
    data=[r for r in rows(baseline) if r['arm']=='AUTO']
    confirmation=[r for r in rows(candidate) if r['arm']=='AUTO']
    fig,axes=plt.subplots(1,2,figsize=(12.5,4.8),layout='constrained')
    norm=Normalize(min(r['findings'] for r in data),max(r['findings'] for r in data));cmap=plt.colormaps['viridis']
    for model in sorted({r['model'] for r in data}):
        rs=sorted((r for r in data if r['model']==model),key=lambda r:r['x']);color=cmap(norm(rs[0]['findings']))
        cs=[r for r in confirmation if r['model']==model and valid(r)]
        for a,value in zip(axes,(lambda r:r['count_ledger']['vm_total'],lambda r:r['native_operations'])):
            a.plot([r['x'] for r in rs],[value(r) if valid(r) else np.nan for r in rs],color=color,alpha=.8,lw=1.2)
            a.scatter([r['x'] for r in cs],[value(r) for r in cs],s=16,facecolors='none',edgecolors=[color],linewidths=.8)
    axes[0].set(title='Python portion: entire request',ylabel='Python VM instructions');axes[0].set_yscale('log')
    axes[1].set(title='Native contraction portion',ylabel='Floating additions + multiplications');axes[1].set_yscale('symlog',linthresh=1)
    for a in axes:a.set_xscale('log',base=2);a.set_xlabel('Requested variables (both states)');a.grid(alpha=.15)
    fig.colorbar(plt.cm.ScalarMappable(norm=norm,cmap=cmap),ax=list(axes),label='Positive findings',shrink=.8)
    fig.suptitle('Current automatic engine • separate work units\nLines: accepted main · circles: same-source confirmations · observation can change clock-dependent choices',fontsize=12)
    finish(fig,out,'automatic_scope')


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for key in ('baseline','candidate','derived','native','out'):p.add_argument('--'+key,type=Path,required=True)
    a=p.parse_args();style();scope(a.baseline,a.candidate,a.out);difficulty(a.derived,a.out);contrasts(a.derived,a.out);native(a.native,a.baseline,a.out);overview(a.baseline,a.derived,a.out);automatic_scope(a.baseline,a.candidate,a.out)
