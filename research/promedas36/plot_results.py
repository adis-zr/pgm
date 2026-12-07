from pathlib import Path
import json,math,sys
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages

root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else Path(__file__).resolve().parent;out=root/'analysis';rows=json.loads((out/'ROWS.json').read_text());primary=[r for r in rows if r['arm']=='candidate']
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False,'axes.grid':True,'grid.alpha':.18,'savefig.dpi':170,'pdf.fonttype':42,'font.family':'DejaVu Sans'})
colors={'A':'#147d92','B':'#b45c13','C':'#714b9b','D':'#686868'}
scopes={'FOCUSED':('--','s'),'ALL':('-','o')}
figures=[]

def series(ax,xkey,ykey,scale=1):
    for profile in 'ABCD':
        for scope,(style,marker) in scopes.items():
            rs=sorted([r for r in primary if r['profile']==profile and r['scope']==scope],key=lambda r:r['R'])
            usable=[r for r in rs if r[ykey] is not None and r[ykey]>=0]
            ax.plot([r[xkey] for r in usable],[r[ykey]/scale if r['limiting_mechanism']!='QUERY_TRANSPORT_E2BIG' else float('nan') for r in usable],style,color=colors[profile],alpha=.65,label=f'{profile} {scope.lower()}')
            for r in usable:
                shape=marker if r['complete'] else 'x'
                ax.scatter(r[xkey],r[ykey]/scale,marker=shape,s=50,color=colors[profile],facecolors='none' if r['complete'] and not r['validated_complete'] else colors[profile],zorder=3)
    ax.set_xscale('log',base=2);ax.set_yscale('symlog',linthresh=1e5) if ykey=='actual_endpoints' else ax.set_yscale('log');ax.set_xlabel('Roots R' if xkey=='R' else 'Encoded size S + q')
    if xkey=='R':ax.set_xticks([32,64,96,128],[32,64,96,128])
    if ykey=='actual_endpoints':ax.set_ylim(bottom=0)

fig,axes=plt.subplots(2,2,figsize=(12,8),constrained_layout=True)
for col,key in enumerate(['R','encoded_size']):
    series(axes[0,col],key,'owned_wall_s');axes[0,col].axhline(120,color='#b22',lw=1,alpha=.5);axes[0,col].set_ylabel('Owned elapsed seconds')
    series(axes[1,col],key,'actual_endpoints');axes[1,col].set_ylabel('Actual directed MPFR endpoints')
fig.suptitle('FM36 frozen public engine: all primary outcomes retained',fontsize=16)
axes[0,0].legend(ncols=2,fontsize=8)
fig.supxlabel('Circles: ALL; squares: focused; crosses: incomplete. Hollow: accuracy unresolved. Zero endpoints = launch rejected. Unknown / unrun rows appear on the status page.',fontsize=8)
figures.append(('SCALING',fig))

fig,axes=plt.subplots(1,2,figsize=(12,4.7),constrained_layout=True)
series(axes[0],'R','peak_rss_bytes',2**20);axes[0].axhline(3072,color='#b22',lw=1);axes[0].set_ylabel('Sampled peak process-tree RSS (MiB)')
for profile in ['A','C']:
    for scope,(style,marker) in scopes.items():
        rs=sorted([r for r in primary if r['profile']==profile and r['scope']==scope],key=lambda r:r['R'])
        axes[1].plot([r['R'] for r in rs],[r['predicted_three_workspace_bytes']/2**20 for r in rs],style+marker,color=colors[profile],label=f'{profile} {scope.lower()}')
axes[1].axhline(2048,color='#b22',lw=1,label='Maximum admitted workspace');axes[1].set(xlabel='Roots R',ylabel='Three-cause projected workspace (MiB)');axes[1].legend(fontsize=8)
fig.suptitle('Projected workspace and measured RSS are different quantities',fontsize=15)
fig.supxlabel('Workspace curves are frozen source-derived quotes, including unrun rows. B and D share A quotes. RSS exists only for closed runs.',fontsize=9)
figures.append(('MEMORY',fig))

savings=json.loads((out/'QUERY_SAVINGS.json').read_text());fig,axes=plt.subplots(1,2,figsize=(11,4.5),constrained_layout=True)
for profile in 'ABC':
    rs=[r for r in savings if r['profile']==profile and r['both_complete'] and r['same_methods']]
    for ax,key in zip(axes,['full_to_focused_endpoints','full_to_focused_time']):
        ax.plot([r['R'] for r in rs],[r[key] for r in rs],'-o',label=profile,color=colors[profile]);ax.axhline(1,color='#777',lw=.5);ax.set_xlabel('Roots R')
axes[0].set_ylabel('ALL / focused directed endpoints');axes[1].set_ylabel('ALL / focused owned elapsed time');axes[0].legend(title='Profile')
fig.suptitle('Query savings on matched complete numerical paths',fontsize=15)
fig.supxlabel('Global likelihood and evidence work remains; only requested recovery and publication shrink. Four sizes do not identify asymptotic time.',fontsize=9)
figures.append(('QUERY_SAVINGS',fig))

fig,ax=plt.subplots(figsize=(12,6),constrained_layout=True);ax.axis('off')
status_colors={'PASS':'#d5eee9','REF ?':'#fff0c4','TRANSPORT':'#f4d2cc','WIDTH':'#dedede','DEADLINE':'#ead7ef','INTERRUPTED':'#edbdbd','UNRUN':'#eeeeee'}
values=[];fills=[]
for profile in 'ABCD':
    cells=[];cs=[]
    for R in [32,64,96,128]:
        for scope in ['FOCUSED','ALL']:
            r=next(r for r in primary if (r['profile'],r['R'],r['scope'])==(profile,R,scope))
            status='PASS' if r['validated_complete'] else 'REF ?' if r['complete'] else {'QUERY_TRANSPORT_E2BIG':'TRANSPORT','CERTIFICATE_WIDTH':'WIDTH','EXECUTION_DEADLINE':'DEADLINE','INTERRUPTED_NO_CLOSURE':'INTERRUPTED','UNRUN_OWNERSHIP_BLOCKED':'UNRUN'}.get(r['limiting_mechanism'],r['limiting_mechanism'])
            cells.append(status);cs.append(status_colors.get(status,'white'))
    values.append(cells);fills.append(cs)
table=ax.table(cellText=values,cellColours=fills,rowLabels=list('ABCD'),colLabels=[f'{R}\n{scope}' for R in [32,64,96,128] for scope in ['Focused','ALL']],cellLoc='center',loc='center');table.auto_set_font_size(False);table.set_fontsize(9);table.scale(1,3)
fig.suptitle('Every frozen primary request, including missing outcomes',fontsize=16)
fig.supxlabel('PASS: public completion and independently checked point accuracy. REF ?: B32 reference too wide. Interrupted has no cleanup receipt.\nFour primary rows and all 12 comparison rows were not launched after ownership closure became unverifiable.',fontsize=10)
figures.append(('STATUS',fig))

with PdfPages(out/'PGM_FM36_PLOTS.pdf') as pdf:
    for name,fig in figures:
        fig.savefig(out/(name+'.png'));pdf.savefig(fig);plt.close(fig)
print('Saved four plot pages')
