"""External work curves with units, numerical failures, and censoring visible."""
import argparse
from collections import defaultdict
import csv
from fractions import Fraction as F
import json
from pathlib import Path
import statistics
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.ticker import FixedLocator,FuncFormatter

COLORS={'PGM signed':'#176b89','PGM automatic':'#48a899','libDAI JTREE':'#a95519','libDAI BP':'#9461ad'}
FP=('fp_add','fp_sub','fp_mul','fp_div','fp_rem')
RAT=('add','subtract','multiply','divide')


def data(pgm,derived,external):
    out=[]
    for directory in (pgm,derived):
        for r in json.loads((directory/'WORK.json').read_text()):
            c=r['count_ledger']; label='PGM signed' if r['arm']=='BLOCK' else 'PGM automatic'
            out.append(dict(engine=label,model=r['model'],task=r['task'],panel=r['panel'],x=r['x'],
              total_variables=r['total_variables'],scope=r['scope'],parent=r['parent'],findings=r['findings'],
              epsilon=r['epsilon'],delta=r['delta'],mode=r['mode'],complete=r['complete'],
              accounting=c['accounting_complete'],numerical='CERTIFIED' if r['complete'] else 'NO_ANSWER',
              instructions=c['vm_total'],instruction_unit='CPython VM instructions',
              arithmetic=sum(c['rational_calls'].get(k,0) for k in RAT),arithmetic_unit='exact rational + - * / calls',
              native_operations=r['native_operations'],math_calls=c['rational_calls'].get('power',0),
              numerical_instructions=c['vm_numerical'],opaque_calls=c['c_call_boundaries'],bulk_memory_bytes=None,
              iterations=None,error_lower_bound=None,phase_work=c['phase_vm'],max_bits=c['max_rational_bits'],
              source_directory=str(directory),source_id=r['id']))
    for r in json.loads((external/'WORK.json').read_text()):
        c=r['counted']; d=c['ledger']; t=d.get('totals',{})
        out.append(dict(engine='libDAI '+r['arm'],model=r['model'],task=r['task'],panel=r['panel'],x=r['x'],
              total_variables=r['total_variables'],scope=r['scope'],parent=r['parent'],findings=r['findings'],
              epsilon=r['epsilon'],delta=r['delta'],mode=r['mode'],complete=c['complete'],
              accounting=d['accounting_complete'],numerical=c.get('numerical_status','NO_ANSWER'),
              instructions=t.get('ir_instructions'),instruction_unit='optimized LLVM IR instructions',
              arithmetic=sum(t.get(k,0) for k in FP),arithmetic_unit='floating + - * / remainder; binary64 inference, binary32 hash bookkeeping',
              native_operations=None,math_calls=t.get('math_calls'),numerical_instructions=d.get('phases',{}).get('inference',{}).get('ir_instructions'),
              opaque_calls=t.get('opaque_calls'),bulk_memory_bytes=t.get('bulk_memory_bytes'),
              iterations=c['side'].get('iterations'),error_lower_bound=c.get('error_lower_bound'),
              phase_work={p:v['ir_instructions'] for p,v in d.get('phases',{}).items()},max_bits=53,
              source_directory=str(external),source_id=r['id']))
    return out


def usable(r):return r['complete'] and r['accounting']


def finish(fig,out,name,pdf):
    for ext in ('png','svg','pdf'):fig.savefig(out/(name+'.'+ext),dpi=180,bbox_inches='tight')
    pdf.savefig(fig,bbox_inches='tight');plt.close(fig)


def style():
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
        'axes.spines.right':False,'axes.titleweight':'medium','savefig.facecolor':'white'})


def groups(rows):
    g=defaultdict(list)
    for r in rows:g[r['engine'],r['model']].append(r)
    for rs in g.values():rs.sort(key=lambda r:r['x'])
    return g


def scope(rows,out,pdf):
    rows=[r for r in rows if r['panel']=='scope'];g=groups(rows)
    fig,ax=plt.subplots(1,2,figsize=(13,5.5),layout='constrained')
    levels=[1,2,4,8,16,32,64,128,'all']
    for engine in COLORS:
        med=defaultdict(list)
        for (e,name),rs in g.items():
            if e!=engine:continue
            first=next(r for r in rs if r['x']==1)
            if not usable(first):continue
            selected=[next((r for r in rs if r['x']==(r['total_variables'] if k=='all' else k)),None) for k in levels]
            yy=[]
            for j,r in enumerate(selected):
                val=r['instructions']/first['instructions'] if r and usable(r) else np.nan
                yy.append(val)
                if np.isfinite(val):med[j].append(val)
            ax[0].plot(range(len(levels)),yy,color=COLORS[e],alpha=.13,lw=.8)
        ax[0].plot(range(len(levels)),[statistics.median(med[j]) if med[j] else np.nan for j in range(len(levels))],
            color=COLORS[engine],label=engine,lw=2.3,marker='o',ms=4,ls='--' if engine=='libDAI BP' else '-')
    ax[0].set(xticks=range(len(levels)),xticklabels=levels,xlabel='Requested variables (both states)',
              ylabel='Recorded work / singleton work',title='Query growth, normalized within each engine')
    ax[0].set_yscale('log');ax[0].grid(alpha=.16);ax[0].legend(fontsize=8)
    ax[0].yaxis.set_major_locator(FixedLocator([.5,1,2,4,8]))
    ax[0].yaxis.set_major_formatter(FuncFormatter(lambda x,p:f'{x:g}×'))
    # Output accuracy and answer availability are inseparable from work claims.
    names=['PGM automatic','PGM signed','libDAI JTREE','libDAI BP']
    statuses=['CERTIFIED','WITHIN','OUTSIDE','UNRESOLVED','NO_ANSWER','CENSORED']
    cs=['#176b89','#56aa91','#d56959','#dcb356','#c3c8cb','#665e63']
    counts={e:{s:sum(r['engine']==e and (r['numerical'] if r['accounting'] else 'CENSORED')==s for r in rows) for s in statuses} for e in names}
    bottom=np.zeros(len(names))
    for s,c in zip(statuses,cs):
        values=np.array([counts[e][s] for e in names])
        if not values.any():continue
        ax[1].barh(names,values,left=bottom,color=c,label=s.replace('_',' ').title())
        for i,v in enumerate(values):
            if v>=10:ax[1].text(bottom[i]+v/2,i,str(v),ha='center',va='center',fontsize=9)
        bottom+=values
    ax[1].set(xlabel='Original nested questions (279 per arm)',title='An answer returned is not an accuracy guarantee')
    ax[1].invert_yaxis();ax[1].legend(fontsize=8,loc='lower right');ax[1].grid(axis='x',alpha=.15)
    fig.suptitle('Promedas • PGM and external operation baselines\nThin lines: individual models · thick lines: medians · BP dashed includes inaccurate answers',fontsize=13)
    fig.text(.01,-.07,'PGM total = Python VM; libDAI total = C++ LLVM IR. Only within-engine growth ratios share an axis.\nThe all endpoint uses each model’s full query (196–1,035 variables).\nWITHIN means verified against PGM intervals at ε = 0.005 on these queries; it gives libDAI no certificate.',fontsize=9)
    finish(fig,out,'external_scope_growth',pdf)


def absolute(rows,out,pdf):
    rows=[r for r in rows if r['panel']=='scope'];g=groups(rows)
    fig,axes=plt.subplots(1,3,figsize=(15,5.3),layout='constrained')
    for (e,name),rs in g.items():
        if e=='PGM automatic':continue
        x=[r['x'] for r in rs]
        target=axes[0] if e=='PGM signed' else axes[1]
        target.plot(x,[r['instructions'] if usable(r) else np.nan for r in rs],color=COLORS[e],alpha=.35,lw=1,
                    ls='--' if e=='libDAI BP' else '-')
        axes[2].plot(x,[r['arithmetic'] if usable(r) else np.nan for r in rs],color=COLORS[e],alpha=.35,lw=1,
                    ls='--' if e=='libDAI BP' else '-')
        for r in rs:
            if usable(r) and r['numerical']=='OUTSIDE':
                target.scatter(r['x'],r['instructions'],marker='x',color='#b52828',s=14,alpha=.4)
                axes[2].scatter(r['x'],r['arithmetic'],marker='x',color='#b52828',s=14,alpha=.4)
            if not usable(r):
                if r['accounting'] and r['instructions']:
                    target.scatter(r['x'],r['instructions'],marker='x',color=COLORS[e],s=14,alpha=.4)
                else:
                    target.scatter(r['x'],.03,transform=target.get_xaxis_transform(),marker='x',color=COLORS[e],s=14,alpha=.4)
    titles=['PGM signed: whole Python request','libDAI: whole compiled request','Arithmetic with precision shown separately']
    labels=['Python VM instructions','LLVM IR instructions','Rational calls / floating operations (precision differs)']
    from matplotlib.lines import Line2D
    for a,title,label in zip(axes,titles,labels):
        a.set(title=title,xlabel='Requested variables',ylabel=label);a.set_xscale('log',base=2);a.set_yscale('log');a.grid(alpha=.15)
    axes[1].legend(handles=[Line2D([],[],color=COLORS[e],ls='--' if e.endswith('BP') else '-',label=e) for e in ('libDAI JTREE','libDAI BP')],fontsize=8)
    axes[2].legend(handles=[Line2D([],[],color=COLORS[e],ls='--' if e.endswith('BP') else '-',label=e+(' • exact rational' if e=='PGM signed' else ' • floating (24/53 bits)')) for e in ('PGM signed','libDAI JTREE','libDAI BP')],fontsize=8)
    fig.suptitle('Absolute work counts • every original query curve\nBrown crosses: work before refusal · red crosses: inaccurate answers · precision differs',fontsize=13)
    finish(fig,out,'external_absolute_work',pdf)


def all_models(rows,out,pdf):
    g=groups([r for r in rows if r['panel']=='scope'])
    fig,axes=plt.subplots(7,4,figsize=(15,19),layout='constrained')
    for ax,name in zip(axes.flat,sorted({name for e,name in g})):
        for e in COLORS:
            rs=g[e,name];first=next(r for r in rs if r['x']==1)
            if usable(first):
                ax.plot([r['x'] for r in rs],[r['instructions']/first['instructions'] if usable(r) else np.nan for r in rs],
                        color=COLORS[e],lw=1.25,ls='--' if e.endswith('BP') else '-',label=e)
                for r in rs:
                    if usable(r) and r['numerical']=='OUTSIDE':
                        ax.scatter(r['x'],r['instructions']/first['instructions'],color='#b52828',marker='x',s=12)
            else:ax.scatter([r['x'] for r in rs],[.02]*len(rs),transform=ax.get_xaxis_transform(),marker='x',s=10,color=COLORS[e],label=e+' refused')
        ax.set(title=name,xlabel='Requested variables');ax.set_xscale('log',base=2);ax.set_yscale('log');ax.grid(alpha=.15);ax.tick_params(labelsize=8)
    axes[0,0].legend(fontsize=6.5)
    fig.supylabel('Recorded work / singleton work, each engine in its own instruction unit')
    fig.suptitle('Every Promedas model • normalized query curves\nRed crosses: inaccurate answers · brown crosses on the axis: no completed answer',fontsize=14)
    finish(fig,out,'external_all_models',pdf)


def findings(rows,out,pdf):
    rows=[r for r in rows if r['panel']=='findings']
    fig,axes=plt.subplots(1,3,figsize=(15,5.2),layout='constrained')
    for e in COLORS:
        for scope in ('root','all'):
            rs=sorted((r for r in rows if r['engine']==e and r['scope']==scope),key=lambda r:r['x'])
            target=axes[0] if e.startswith('PGM') else axes[1]
            ls='-' if scope=='all' else '--';marker='o' if scope=='all' else '^'
            target.plot([r['x'] for r in rs],[r['instructions'] if usable(r) else np.nan for r in rs],color=COLORS[e],ls=ls,marker=marker,ms=3,label=e+' / '+scope)
            if e!='PGM automatic':
                axes[2].plot([r['x'] for r in rs],[r['arithmetic'] if usable(r) else np.nan for r in rs],color=COLORS[e],ls=ls,marker=marker,ms=3,label=e+' / '+scope)
            for r in rs:
                if usable(r) and r['numerical']=='OUTSIDE':
                    target.scatter(r['x'],r['instructions'],marker='x',color='#b52828',s=35,zorder=5)
                    if e!='PGM automatic':axes[2].scatter(r['x'],r['arithmetic'],marker='x',color='#b52828',s=35,zorder=5)
                if not usable(r):
                    if r['accounting'] and r['instructions']:
                        target.scatter(r['x'],r['instructions'],marker='x',color=COLORS[e],s=35)
                    else:
                        target.scatter(r['x'],.03,transform=target.get_xaxis_transform(),marker='x',color=COLORS[e],s=35)
    for a,title,ylabel in zip(axes,['PGM total Python work','libDAI total compiled work','Arithmetic: rational vs floating'],
                ['Python VM instructions','LLVM IR instructions','Arithmetic operations; precision differs']):
        a.set(title=title,xlabel='Retained positive findings',ylabel=ylabel);a.set_yscale('log');a.grid(alpha=.15);a.legend(fontsize=7)
    fig.suptitle('Structural scaling • finding-chain prefixes of Promedus_30\nAll roots retained · all outputs (solid), one root (dashed) · red crosses: inaccurate answers',fontsize=13)
    finish(fig,out,'external_findings_scaling',pdf)


def coupling(rows,out,pdf):
    rows=[r for r in rows if r['panel']=='coupling' and r['scope']=='single']
    models=sorted({r['parent'] for r in rows});fig,axes=plt.subplots(1,4,figsize=(15,4.8),layout='constrained',sharey=True)
    values=[]
    for a,name in zip(axes,models):
        for e in COLORS:
            rs=sorted((r for r in rows if r['parent']==name and r['engine']==e),key=lambda r:r['x'])
            start=rs[0]
            if usable(start):
                values.extend(r['instructions']/start['instructions'] for r in rs if usable(r))
                a.plot([r['x'] for r in rs],[r['instructions']/start['instructions'] if usable(r) else np.nan for r in rs],
                       color=COLORS[e],marker='o',label=e,ls='--' if e.endswith('BP') else '-')
            for r in rs:
                if usable(r) and usable(start) and r['numerical']=='OUTSIDE':
                    a.scatter(r['x'],r['instructions']/start['instructions'],marker='x',color='#b52828',s=45,zorder=5)
                if not usable(r):a.scatter(r['x'],.03,transform=a.get_xaxis_transform(),marker='x',color=COLORS[e],s=35)
                elif e.endswith('BP'):
                    a.annotate(str(r['iterations'])+' it.',(r['x'],r['instructions']/start['instructions']),xytext=(0,6),textcoords='offset points',fontsize=7,ha='center',color=COLORS[e])
        a.set(title=name,xlabel='Inhibition power',xticks=[1,2,4]);a.grid(alpha=.15)
    axes[0].set(ylabel='Work / power-1 work',ylim=(min(values)*.95,max(values)*1.05))
    axes[0].yaxis.set_major_formatter(FuncFormatter(lambda x,p:f'{x:g}×'))
    axes[0].legend(fontsize=7)
    fig.suptitle('Hidden difficulty • same graph and same singleton question\nBP iteration counts shown · red crosses: inaccurate answers · brown crosses: refusal',fontsize=13)
    finish(fig,out,'external_coupling_scaling',pdf)


def contracts(rows,out,pdf):
    rows=[r for r in rows if r['panel']=='contract' and r['mode']=='auto'];models=sorted({r['parent'] for r in rows})
    fig,axes=plt.subplots(2,2,figsize=(12,8),layout='constrained')
    for col,(field,fixed) in enumerate([('epsilon',dict(delta='1/1000000')),('delta',dict(epsilon='1/200'))]):
        growth=[]
        for e in ('PGM signed','libDAI JTREE','libDAI BP'):
            for name in models:
                rs=sorted((r for r in rows if r['engine']==e and r['parent']==name and all(r[k]==v for k,v in fixed.items())),key=lambda r:1/F(r[field]))
                start=rs[0]
                if not usable(start):continue
                growth.extend(r['instructions']/start['instructions'] for r in rs if usable(r))
                x=[float(1/F(r[field])) for r in rs]
                axes[0,col].plot(x,[r['instructions']/start['instructions'] if usable(r) else np.nan for r in rs],color=COLORS[e],alpha=.7,marker='o',ls='--' if e.endswith('BP') else '-')
                axes[1,col].plot(x,[r['error_lower_bound'] if usable(r) and r['error_lower_bound'] is not None else np.nan for r in rs],color=COLORS[e],alpha=.7,marker='o',ls='--' if e.endswith('BP') else '-')
        for a in axes[:,col]:a.set_xscale('log');a.set_xlabel('1 / '+field+' (stricter →)');a.grid(alpha=.15)
        axes[0,col].set(title=('Accuracy demand' if field=='epsilon' else 'Confidence demand'),ylabel='Work / least-strict work',
                        ylim=(min(.95,min(growth)*.98),max(1.05,max(growth)*1.02)))
        axes[1,col].set(ylabel='Certified lower bound on absolute error');axes[1,col].set_yscale('symlog',linthresh=1e-5)
        if field=='epsilon':
            xs=sorted({float(1/F(r['epsilon'])) for r in rows})
            axes[1,col].plot(xs,[1/x for x in xs],ls=':',color='black',label='Requested epsilon')
        else:axes[1,col].axhline(.005,ls=':',color='black',label='Requested epsilon')
        axes[1,col].legend(fontsize=8)
        axes[1,col].set_ylim(bottom=0)
    from matplotlib.lines import Line2D
    axes[0,0].legend(handles=[Line2D([],[],color=COLORS[e],ls='--' if e.endswith('BP') else '-',label=e) for e in ('PGM signed','libDAI JTREE','libDAI BP')],fontsize=8)
    fig.suptitle('Contract scaling • fixed external arms are not retuned to the requested guarantee\nFlat work does not imply the request is met; exact-mode rows are included in the data tables',fontsize=13)
    finish(fig,out,'external_contract_scaling',pdf)


def summarize(rows):
    report={}
    for e in COLORS:
        rs=[r for r in rows if r['engine']==e];scope=[r for r in rs if r['panel']=='scope'];ratios=[];ar=[];nin=[]
        for (engine,name),q in groups(scope).items():
            first=next(r for r in q if r['x']==1);last=next(r for r in q if r['x']==r['total_variables'])
            if usable(first) and usable(last):
                ratios.append(last['instructions']/first['instructions']);ar.append(last['arithmetic']/first['arithmetic'])
                if first['numerical_instructions']:nin.append(last['numerical_instructions']/first['numerical_instructions'])
        report[e]=dict(cells=len(rs),completed=sum(usable(r) for r in rs),
            original=dict(cells=len(scope),completed=sum(usable(r) for r in scope),
                          numerical={s:sum(r['numerical']==s for r in scope) for s in sorted({r['numerical'] for r in scope})}),
            paired_models=len(ratios),all_singleton_growth=dict(median=statistics.median(ratios),minimum=min(ratios),maximum=max(ratios)),
            arithmetic_growth=dict(median=statistics.median(ar),minimum=min(ar),maximum=max(ar)),
            numerical_instruction_growth=dict(median=statistics.median(nin),minimum=min(nin),maximum=max(nin)))
    return report


def main(a):
    a.out.mkdir(parents=True,exist_ok=False);style();rows=data(a.pgm,a.derived,a.external)
    (a.out/'CURVES.json').write_text(json.dumps(rows,indent=2)+'\n')
    fields=[k for k in rows[0] if k!='phase_work']
    with (a.out/'CURVES.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows({k:r[k] for k in fields} for r in rows)
    summary=summarize(rows);(a.out/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n')
    with PdfPages(a.out/'PROMEDAS_R29_PLOTS.pdf') as pdf:
        for fn in (scope,absolute,all_models,findings,coupling,contracts):fn(rows,a.out,pdf)
    print(json.dumps(summary,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('pgm','derived','external','out'):p.add_argument('--'+name,type=Path,required=True)
    main(p.parse_args())
