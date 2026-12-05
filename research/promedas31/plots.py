"""Overlay frozen baselines without conflating operation units or refusals."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
import numpy as np


def run(a):
    a.out.mkdir(parents=True,exist_ok=False)
    d=json.loads((a.analysis/'ANALYSIS.json').read_text());rows=d['rows']
    with (a.analysis/'PROMEDAS_R31_CURVES.csv').open() as f:curves=list(csv.DictReader(f))
    colors=dict(new='#14786B',old='#A35136',main='#7450A4',JTREE='#286DA8',BP='#B07C18')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,
                         'axes.spines.right':False,'figure.dpi':140,'savefig.dpi':170})
    figures=[]
    def finish(fig,name,note):
        fig.text(.10,.015,note,fontsize=8.5);fig.subplots_adjust(bottom=.18)
        for ext in ('png','svg'):fig.savefig(a.out/(name+'.'+ext),bbox_inches='tight')
        figures.append(fig)
    truth=lambda x:str(x)=='True'
    real=sorted((r for r in rows if r['panel']=='scope' and r['scope']=='all'),key=lambda r:int(r['model'].split('_')[-1]))
    x=np.arange(len(real));labels=[r['model'].replace('Promedus_','P') for r in real]
    fig,(ax,bx)=plt.subplots(2,1,figsize=(12,8),sharex=True)
    ax.plot(x,[r['actual'] for r in real],'-o',color=colors['new'],ms=4,label='Round31: 28/28 certified')
    for ok,marker,label in [(True,'o','Round30 certified: 10/28'),(False,'x','Round30 refused: spent work')]:
        ids=[i for i,r in enumerate(real) if r['previous_complete']==ok]
        ax.scatter(ids,[real[i]['rare_actual'] for i in ids],marker=marker,color=colors['old'],s=28,label=label)
    ax.set(yscale='log',ylabel='Directed MPFR endpoint operations',title='Original Promedas: the representation gap closes')
    ax.legend(fontsize=8.5,ncol=2);ax.grid(axis='y',which='both',alpha=.17)
    bx.plot(x,[r['vm'] for r in real],'-o',color=colors['new'],ms=4,label='Round31 whole-process VM')
    bx.plot(x,[r['previous_vm'] for r in real],'--',color=colors['old'],label='Round30 whole-process VM (includes refusals)')
    mains={r['model']:r for r in curves if r['engine']=='PGM automatic (frozen Round28/29)'}
    bx.plot(x,[int(mains[r['model']]['instructions']) for r in real],'-s',ms=3,color=colors['main'],label='Accepted main: 28/28 certified; native work separate')
    bx.set(yscale='log',ylabel='Python VM instructions');bx.set_xticks(x,labels,rotation=70)
    bx.legend(fontsize=8.2,ncol=1);bx.grid(axis='y',which='both',alpha=.17)
    finish(fig,'PROMEDAS_R31_REAL','Exposed models; categorical axis, not a scaling experiment. Main also performs native arithmetic.\nFailed Round30 work is marked explicitly; completing those questions can require more work, especially P30.')

    growth=sorted((r for r in rows if r['panel']=='growth' and r['scope']=='all'),key=lambda r:r['x'])
    bymodel={r['model']:r for r in growth};s=np.array([r['size'] for r in growth],float)
    fig,ax=plt.subplots(figsize=(10,6))
    for field,name,style,color in [('vm','Round31: certified Python VM','-o',colors['new']),
                                 ('previous_vm','Round30: certified Python VM','--s',colors['old'])]:
        vals=np.array([r[field] for r in growth]);ax.loglog(s,vals/vals[0],style,color=color,label=name,ms=5)
    ax.loglog(s,(s/s[0])**2,':',lw=2.3,color='#333840',label='Quadratic guide, anchored at first size')
    for engine,unit,color,marker in [('frozen main automatic','Python VM',colors['main'],'s'),
        ('libDAI JTREE','LLVM IR',colors['JTREE'],'D'),('libDAI BP','LLVM IR',colors['BP'],'^')]:
        rs=sorted((r for r in curves if r['engine']==engine and r['panel']=='growth' and r['scope']=='all'
                  and truth(r['complete']) and truth(r['accounting'])),key=lambda r:int(r['x']))
        if not rs:continue
        values=np.array([int(r['instructions']) for r in rs]);xx=[bymodel[r['model']]['size'] for r in rs]
        ax.loglog(xx,values/values[0],'-'+marker,color=color,ms=5,label=engine+': '+unit+(' (no certificate)' if engine.endswith('BP') else ''))
        if engine=='frozen main automatic':
            native=[r for r in rs if r.get('native_operations')]
            if native:ax.loglog([bymodel[r['model']]['size'] for r in native],
                np.array([int(r['native_operations']) for r in native])/int(native[0]['native_operations']),'-P',
                color='#A65D9E',label='Frozen main native adds + multiplies')
    ax.set(xlabel='Encoded source + requested coordinates (+1)',ylabel='Work / same engine and unit at first size',
           title='Growing mechanism control: planning overhead is charged')
    ax.legend(fontsize=8,loc='upper left');ax.grid(True,which='both',alpha=.16)
    finish(fig,'PROMEDAS_R31_GROWTH','Each series uses its own unit; these are growth factors, not cross-language speed ratios.\nCompletion curves end at refusals/censoring. The guide is separate from the proved arithmetic budget.\nNew planning/checkpoints add 7–22% VM on these six sizes; numerical endpoint counts are unchanged.')

    fig,ax=plt.subplots(figsize=(10,6))
    for panel,marker,label in [('scope','o','Real exposed questions'),('growth','s','Growing controls'),('hidden-difficulty','^','Hidden-difficulty controls')]:
        rs=[r for r in rows if r['panel']==panel and r['complete']]
        ax.scatter([r['size'] for r in rs],[r['actual'] for r in rs],marker=marker,s=32,label=label,alpha=.8)
    bad=[r for r in rows if not r['complete']]
    ax.scatter([r['size'] for r in bad],[r['actual'] for r in bad],marker='x',color='#AE283B',s=70,label='Uncertified: spent work only')
    xx=np.geomspace(min(r['size'] for r in rows),max(r['size'] for r in rows),100)
    ax.loglog(xx,4096+256*xx+256*xx*xx,':',color='#333840',lw=2.5,label='Proved path budget: 4096 + 256s + 256s²')
    ax.set(xscale='log',yscale='log',xlabel='Encoded source + requested coordinates (+1)',
           ylabel='Directed MPFR endpoint operations',title='One quadratic budget includes successful and failed routes')
    ax.legend(fontsize=8.5);ax.grid(True,which='both',alpha=.16)
    finish(fig,'PROMEDAS_R31_BOUND','Fixed ε = .005; precision follows the frozen logarithmic source-size rule. This proves bounded numerical\nwork for an attempt, not completion for every model, strict quadratic bit cost or a public-engine end-to-end bound.')

    fig,axes=plt.subplots(1,3,figsize=(12,5.4),sharey=True)
    for ax,R in zip(axes,(8,32,64)):
        rs=sorted((r for r in rows if r['panel']!='scope' and r['scope']=='all' and r['x']==R),key=lambda r:r['strength'])
        ax.plot([r['strength'] for r in rs],[r['actual'] for r in rs],'-',color=colors['new'])
        for r in rs:
            ax.scatter(r['strength'],r['actual'],marker='o' if r['complete'] else 'x',s=55,
                color=colors['new'] if r['complete'] else '#AE283B')
            ax.annotate(r['executed'].replace(';',' → '),(r['strength'],r['actual']),
                        xytext=(0,10),textcoords='offset points',ha='center',fontsize=7.5)
        ax.set(xscale='log',yscale='log',title=f'{R} causes / {R} findings',xlabel='Ordinary-cause prior multiplier')
        ax.set_xticks([1,4,16],['1×','4×','16×']);ax.grid(True,which='both',alpha=.16)
    axes[0].set_ylabel('Directed endpoint operations')
    fig.suptitle('Same graph and question, different hidden difficulty')
    finish(fig,'PROMEDAS_R31_HIDDEN','Circles are certified; crosses are refusals. At 8 causes, the funded finding fallback resolves 16×.\nAt 32 and 64 causes, the cutoff is insufficient and the finding expansion exceeds the quadratic budget.')

    fig,(ax,bx)=plt.subplots(2,1,figsize=(12,8))
    certified=[r for r in rows if r['complete']]
    ratios=sorted(r['chooser_over_best'] for r in certified)
    ax.plot(np.arange(1,len(ratios)+1),ratios,color=colors['new'],lw=2)
    ax.axhline(1,ls=':',color='#333840');ax.set(xlabel='Certified questions, sorted by ratio',ylabel='Chooser / best certifying admitted arm',
        title='Forced-arm check: bounded choice has a measurable price')
    ax.grid(alpha=.17)
    for engine,color,marker in [('libDAI JTREE (frozen Round28/29)',colors['JTREE'],'D'),
                               ('libDAI BP (frozen Round28/29)',colors['BP'],'^')]:
        by={r['model']:r for r in curves if r['engine']==engine}
        ids=[i for i,r in enumerate(real) if truth(by[r['model']]['complete'])]
        bx.scatter(ids,[int(by[real[i]['model']]['instructions']) for i in ids],color=color,marker=marker,s=30,label=engine.split(' (')[0])
        outside=[i for i in ids if by[real[i]['model']]['numerical']=='OUTSIDE']
        bx.scatter(outside,[int(by[real[i]['model']]['instructions']) for i in outside],color='#AE283B',marker='x',s=60)
    bx.scatter([],[],color='#AE283B',marker='x',label='Outside ε = .005');bx.set_yscale('log')
    bx.set_xticks(x,labels,rotation=70);bx.set_ylabel('libDAI LLVM IR instructions');bx.legend(fontsize=8.5)
    bx.grid(axis='y',which='both',alpha=.17)
    finish(fig,'PROMEDAS_R31_CHOICES_AND_LIBDAI','Top: directed endpoint work, including failed first routes; a measured ratio, not a general regret theorem.\nBottom: frozen external baseline; absent JTREE points are refusals. BP accuracy is checked, not certified.')
    with PdfPages(a.out/'PROMEDAS_R31_PLOTS.pdf') as pdf:
        for fig in figures:pdf.savefig(fig,bbox_inches='tight');plt.close(fig)
    print(json.dumps(dict(figures=len(figures),curve_rows=len(curves))))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--analysis',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    run(p.parse_args())
