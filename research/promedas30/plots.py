"""Precision-labelled research curves; failures never become cheap successes."""
import argparse
import csv
from fractions import Fraction as F
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np

from .campaign import save


def external_count(row):
    d=row['counted']['ledger']
    return d.get('totals',{}).get('ir_instructions')


def run(a):
    a.out.mkdir(parents=True,exist_ok=False)
    candidate=json.loads((a.candidate/'WORK.json').read_text())
    external=json.loads((a.external/'WORK.json').read_text())
    baseline=json.loads((a.baseline/'WORK.json').read_text())
    diagnosis=json.loads(a.diagnosis.read_text())
    with a.prior_csv.open() as f:
        prior=[r for r in csv.DictReader(f) if r['panel']=='scope' and r['x']==r['total_variables']
               and r['engine'] in ('PGM automatic','libDAI JTREE','libDAI BP')]
    growth=[r for r in candidate if r['panel']=='growth' and r['scope']=='all']
    by_model={r['model']:r for r in growth}
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                         'axes.spines.right':False,'figure.dpi':150,'savefig.dpi':180})
    figures=[]
    def finish(fig,name):
        figures.append((name,fig));fig.savefig(a.out/(name+'.png'),bbox_inches='tight')
        fig.savefig(a.out/(name+'.svg'),bbox_inches='tight')

    fig,ax=plt.subplots(figsize=(10,6))
    s=np.array([r['work']['size'] for r in growth],dtype=float)
    vm=np.array([r['observer']['vm_instructions'] for r in growth],dtype=float)
    ax.loglog(s,vm/vm[0],'-o',lw=2.4,color='#126C65',label='Candidate: certified; Python VM')
    ax.loglog(s,(s/s[0])**2,':',lw=2.5,color='#30343B',label='Quadratic growth guide, anchored at first size')
    old={r['model']:r for r in baseline}
    bs=[old[r['model']] for r in growth if r['model'] in old]
    valid=[r for r in bs if r['complete'] and r.get('count_ledger',{}).get('accounting_complete')]
    if valid:
        base=valid[0]['count_ledger']['vm_total']
        ax.loglog([by_model[r['model']]['work']['size'] for r in valid],
                  [r['count_ledger']['vm_total']/base for r in valid],'-s',color='#6450A1',label='Frozen main: certified; Python VM')
        native=[r for r in valid if r.get('native_operations')]
        if native:
            base=native[0]['native_operations']
            ax.loglog([by_model[r['model']]['work']['size'] for r in native],
                      [r['native_operations']/base for r in native],'-P',color='#9A5793',
                      label='Frozen main: native adds + multiplies')
    for arm,color,marker in [('JTREE','#286DA8','D'),('BP','#B36622','^')]:
        rs=[r for r in external if r['panel']=='growth' and r['scope']=='all' and r['arm']==arm]
        rs.sort(key=lambda r:r['x'])
        counted=[r for r in rs if r['counted']['ledger'].get('accounting_complete')]
        if not counted:continue
        denom=external_count(counted[0])
        complete=[r for r in counted if r['counted']['complete']]
        if complete:
            ax.loglog([by_model[r['model']]['work']['size'] for r in complete],
                      [external_count(r)/denom for r in complete],('--' if arm=='BP' else '-'),marker=marker,color=color,
                      label='libDAI '+arm+': LLVM IR'+('; no certificate' if arm=='BP' else ''))
        wrong=[r for r in complete if r['counted'].get('numerical_status')!='WITHIN']
        if wrong:ax.scatter([by_model[r['model']]['work']['size'] for r in wrong],
                            [external_count(r)/denom for r in wrong],marker='x',s=95,color='#B62935',zorder=5)
    ax.set(xlabel='Source entries + scope references + requested coordinates (+1)',ylabel='Work count / same engine and unit at first size',
           title='Growing Promedas mechanism control: completed inference')
    ax.grid(True,which='both',alpha=.16);ax.legend(loc='upper left',fontsize=8.5)
    fig.text(.12,.015,'Each series is normalized in its own unit; Python excludes native interiors. The dotted guide is not a proof.\nRefused or censored attempts leave the completion curves; their recorded spent work remains in the CSV.',fontsize=8.5)
    fig.subplots_adjust(bottom=.19);finish(fig,'PROMEDAS_R30_GROWTH')

    fig,ax=plt.subplots(figsize=(10,6))
    ops=np.array([r['work']['endpoint_operations'] for r in growth],dtype=float)
    bound=np.array([r['work']['endpoint_operation_bound'] for r in growth],dtype=float)
    ax.loglog(s,ops,'-o',lw=2.4,color='#126C65',label='Executed directed endpoint operations')
    ax.loglog(s,bound,':',lw=2.5,color='#30343B',label='Proved schedule envelope: 4096 + 256s + 256s²')
    for x,y,r in zip(s,ops,growth):ax.annotate(str(r['work']['precision_bits'])+' bits',(x,y),xytext=(0,8),textcoords='offset points',ha='center',fontsize=8)
    ax.set(xlabel='Source entries + scope references + requested coordinates (+1)',ylabel='Directed MPFR endpoint operations',
           title='Quadratic numerical schedule: a scoped theorem')
    ax.grid(True,which='both',alpha=.16);ax.legend(fontsize=9)
    fig.text(.12,.02,'This bound covers the numerical schedule. Source checks, Python control and publication are also\nmeasured in the whole-process ledger; a full public-engine bound and broad real-family coverage remain open.',fontsize=8.5)
    fig.subplots_adjust(bottom=.18);finish(fig,'PROMEDAS_R30_KERNEL_BOUND')

    rank={'CERTIFIED':0,'TAIL_BOUND_TOO_LOOSE':1,'RETAINED_REGION_TOO_SMALL':2,'BORDERLINE':3}
    ds=sorted(diagnosis['rows'],key=lambda r:(rank[r['cause']],r['model']))
    originals={r['model']:r for r in candidate if r['panel']=='scope' and r['scope']=='all'}
    caps=[]
    for r in ds:
        result=json.loads((a.candidate/originals[r['model']]['id']/'plain/result.json').read_text())
        cap=F(result['tail_bound']);z=F(result['retained_normalized_mass'][0]);caps.append(float(cap/(z+cap)))
    fig,ax=plt.subplots(figsize=(12,6))
    x=np.arange(len(ds));actual=[r['true_omitted_fraction_upper'] for r in ds]
    ax.vlines(x,actual,caps,color='#AEB4BC',lw=1.5)
    ax.scatter(x,actual,color='#286DA8',label='Actual omitted posterior mass (exact diagnostic)',s=34,zorder=3)
    ax.scatter(x,caps,marker='^',color='#B36622',label='Upper bound used by candidate',s=36,zorder=3)
    ax.axhline(.01,color='#30343B',ls=':',lw=2,label='1% mass-width threshold for ε = .005')
    ax.set_yscale('log');ax.set_ylim(min(actual)*.55,1.5)
    ax.set_xticks(x,[r['model'].replace('Promedus_','P') for r in ds],rotation=70)
    ax.set(ylabel='Omitted posterior fraction / enclosing width',title='Real Promedas: distinguish missing explanations from loose certificates')
    ax.grid(axis='y',which='both',alpha=.16);ax.legend(loc='upper left',fontsize=8.5)
    fig.text(.12,.015,'10 certified | 3 need a tighter remainder bound | 15 need a richer retained representation or query-specific tail treatment.\nThe 1% test concerns this uniform enclosure; it is not an impossibility bound for other inference methods.',fontsize=8.5)
    fig.subplots_adjust(bottom=.22);finish(fig,'PROMEDAS_R30_REMAINING')

    fig,ax=plt.subplots(figsize=(10,6))
    for R,color in [(8,'#126C65'),(32,'#286DA8'),(64,'#6450A1')]:
        rs=sorted([r for r in candidate if r['panel']!='scope' and r['scope']=='all' and r['x']==R],key=lambda r:r['strength'])
        widths=[]
        for r in rs:
            d=json.loads((a.candidate/r['id']/'plain/result.json').read_text());u=F(d['tail_bound']);z=F(d['retained_normalized_mass'][0])
            widths.append(float(u/(z+u)))
        ax.loglog([r['strength'] for r in rs],widths,'-o',color=color,label=f'{R} causes / {R} findings')
    ax.axhline(.01,color='#30343B',ls=':',lw=2,label='Completion threshold before rounding')
    ax.set_xticks([1,4,16],['1×','4×','16×']);ax.set(xlabel='Ordinary-cause prior multiplier; graph and questions fixed',
        ylabel='Certified omitted-mass width',title='Hidden difficulty: the certificate detects the loss of concentration')
    ax.legend(fontsize=9);ax.grid(True,which='both',alpha=.16)
    fig.text(.12,.02,'This candidate always retains up to two active causes. It detects harder posterior mass but does not\nyet adapt its representation to capture it. Failed certificates remain refusals.',fontsize=8.5)
    fig.subplots_adjust(bottom=.18);finish(fig,'PROMEDAS_R30_HIDDEN_DIFFICULTY')

    # These original-model endpoints are categorical, not an asymptotic axis.
    models=sorted(originals,key=lambda name:int(name.split('_')[-1]));x=np.arange(len(models))
    old={(r['engine'],r['model']):r for r in prior}
    fig,(ax,bx)=plt.subplots(2,1,figsize=(12,8),sharex=True)
    ax.plot(x,[int(old['PGM automatic',m]['instructions']) for m in models],'-s',
            color='#6450A1',ms=4,label='Frozen main automatic: 28/28 certified')
    for complete,color,marker,label in [(True,'#126C65','o','Research candidate: 10/28 certified'),
                                      (False,'#B62935','x','Candidate refusal: spent work only')]:
        xs=[i for i,m in enumerate(models) if originals[m]['complete']==complete]
        ax.scatter(xs,[originals[models[i]]['observer']['vm_instructions'] for i in xs],color=color,marker=marker,label=label,s=32)
    ax.set_yscale('log');ax.set_ylabel('Python VM instructions');ax.legend(fontsize=8.5)
    ax.set_ylim(top=4*max(originals[m]['observer']['vm_instructions'] for m in models))
    ax.set_title('Original Promedas, all-query endpoints: the candidate is not a replacement')
    for engine,color,marker in [('libDAI JTREE','#286DA8','D'),('libDAI BP','#B36622','^')]:
        xs=[i for i,m in enumerate(models) if old[engine,m]['complete']=='True']
        bx.scatter(xs,[int(old[engine,models[i]]['instructions']) for i in xs],color=color,marker=marker,s=30,label=engine+' returned points')
        wrong=[i for i in xs if old[engine,models[i]]['numerical']=='OUTSIDE']
        bx.scatter(wrong,[int(old[engine,models[i]]['instructions']) for i in wrong],color='#B62935',marker='x',s=60)
    bx.scatter([],[],color='#B62935',marker='x',label='Outside ε = .005')
    bx.set_yscale('log');bx.set_ylabel('LLVM IR instructions');bx.legend(fontsize=8.5)
    bx.set_xticks(x,[m.replace('Promedus_','P') for m in models],rotation=70)
    for axis in (ax,bx):axis.grid(axis='y',which='both',alpha=.16)
    fig.text(.10,.015,'Main/libDAI are unchanged Round28/29 observations. Model order is categorical. Instruction units differ.\nlibDAI points have no interval certificate; absent JTREE points are refusals. Raw counts and status remain in the CSV.',fontsize=8.5)
    fig.subplots_adjust(bottom=.16,hspace=.12);finish(fig,'PROMEDAS_R30_ORIGINAL_ENDPOINTS')

    with PdfPages(a.out/'PROMEDAS_R30_PLOTS.pdf') as pdf:
        for _,fig in figures:pdf.savefig(fig,bbox_inches='tight')
    for _,fig in figures:plt.close(fig)
    records=[]
    for r in candidate:
        records.append(dict(engine='research candidate',model=r['model'],scope=r['scope'],panel=r['panel'],x=r['x'],
          complete=r['complete'],numerical='CERTIFIED' if r['complete'] else r['outcome'],accounting=r['observer']['complete'],
          instructions=r['observer']['vm_instructions'],unit='Python VM',endpoint_operations=r['work']['endpoint_operations'],
          precision=r['work']['precision_bits'],size=r['work']['size'],quadratic_endpoint_bound=r['work']['endpoint_operation_bound']))
    for r in external:
        records.append(dict(engine='libDAI '+r['arm'],model=r['model'],scope=r['scope'],panel=r['panel'],x=r['x'],
          complete=r['counted']['complete'],numerical=r['counted'].get('numerical_status','NO_ANSWER'),
          accounting=r['counted']['ledger']['accounting_complete'],instructions=external_count(r),unit='LLVM IR'))
    for r in baseline:
        ledger=r.get('count_ledger') or {}
        records.append(dict(engine='frozen main automatic',model=r['model'],scope='all',panel=r['panel'],x=r['x'],
          complete=r['complete'],numerical='CERTIFIED' if r['complete'] else r['outcome'],accounting=ledger.get('accounting_complete'),
          instructions=ledger.get('vm_total'),unit='Python VM',native_operations=r.get('native_operations')))
    for r in prior:
        records.append(dict(engine=r['engine']+' (frozen Round28/29)',model=r['model'],scope='all',panel='scope',x=r['x'],
          complete=r['complete']=='True',numerical=r['numerical'],accounting=r['accounting']=='True',
          instructions=int(r['instructions']),unit=r['instruction_unit'],native_operations=r['native_operations']))
    fields=list(dict.fromkeys(k for r in records for k in r))
    with (a.out/'PROMEDAS_R30_CURVES.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(records)
    save(a.out/'PLOT_DATA.json',dict(rows=records,notes=['VM and IR units are distinct','Incomplete counters are censored spent work, not cost to complete inference','The growth guide and proven numerical envelope are different claims']))
    print(json.dumps(dict(figures=len(figures),rows=len(records))))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for x in ('candidate','external','baseline','diagnosis','prior-csv','out'):p.add_argument('--'+x,type=Path,required=True)
    run(p.parse_args())
