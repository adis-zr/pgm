"""Generate review tables and plots from the closed FM36-R evidence."""
from pathlib import Path
import json,sys,hashlib

ROOT=Path(sys.argv[1]).resolve()
def read(p):return json.loads(Path(p).read_text())
def table(headers,rows):
    return '\n'.join(['| '+' | '.join(headers)+' |','| '+' | '.join(['---']*len(headers))+' |']+['| '+' | '.join(map(str,r))+' |' for r in rows])
def f(x):return 'unknown' if x is None else f'{x:,.3f}'

def main():
    rows=read(ROOT/'analysis/ROWS.json');s=read(ROOT/'analysis/SUMMARY.json');cfg=read(ROOT/'FREEZE.json')
    assert s['all_owned_closed'] and s['ordinary_closed_launches']==26 and s['controls_parity']
    assert not any(s[k] for k in ['budget_errors','identity_errors','frozen_errors','transport_errors','invalid'])
    assert s['transport_worker_binding_seen']==14
    primary=[r for r in rows if r['cohort']=='primary'];controls=[r for r in rows if r['cohort']=='control'];comparisons=[r for r in rows if r['cohort']=='comparison']
    oldroot=ROOT.parent/'fm36'
    if not oldroot.exists():oldroot=ROOT/'original'/'FM36'
    oldrows={r['id']:r for r in read(oldroot/'analysis/ROWS.json')}
    ptable=table(['Request','Result','Published','Independent accuracy','Owned seconds','Limiting mechanism'],[[r['id'],r['raw_outcome'],f"{r['published']:,}/{r['q']:,}",r['accuracy_status'],f(r['owned_wall_s']),r['limiting_mechanism']] for r in primary])
    ctable=table(['Control','Original seconds','Repair seconds','Answers and numerical ledger'],[[r['task'],f(oldrows[r['task']]['owned_wall_s']),f(r['owned_wall_s']),'IDENTICAL'] for r in controls])
    cmp=[]
    for model in ['A064','C064','A128','C128']:
        for arm in ['candidate','base','JTREE','BP']:
            r=next(x for x in rows if x['model']==model and x['scope']=='ALL' and x['arm']==arm)
            cmp.append([model,arm,'COMPLETE' if r['complete'] else r['limiting_mechanism'],r['accuracy_status'],f"{r['published']:,}/{r['q']:,}",f(r['owned_wall_s']),f"{r['max_reference_error_upper']:.8g}" if r['published'] else '—'])
    comptable=table(['Model ALL','Arm','Outcome','Accuracy','Published','Owned seconds','Max point-error bound'],cmp)
    boundtable=table(['Request','Planned precision bits','Three-cause workspace bytes','Admission','Known endpoint subtotal'],[[r['id'],r['actual_precision_bits'],r['three_workspace_bytes'],r['three_admission'],r['known_endpoint_subtotal'] if r['known_endpoint_subtotal'] is not None else 'UNKNOWN'] for r in primary])
    title='# FM36-R explicit-query transport repair\n\n'
    text=title+f'''The transport repair is ready for Field Marshal review. The 171 targeted tests and both installed public-API boundary checks passed. All four matched controls retained identical answers, guarantees, query descriptors and numerical work. The frozen qualification ran all ten requested primary cases and all twelve comparisons, with all 26 owned jobs closed. Production was changed only for query transport; nothing was pushed or merged.

Of the ten primary cases, {s['primary_complete']}/10 completed and {s['primary_validated_complete']}/10 passed independent point-accuracy validation, publishing {s['primary_published']:,} coordinates. Later numerical/workspace/time limits remain actual results. The original B32 reference gap and finite-precision proof gap remain OPEN.

All 14 candidate calls (four controls plus ten primary requests) recorded a matching worker query fingerprint. Every launched candidate attempt had the expected owned-file byte and coordinate counts. No candidate E2BIG failure occurred.

## Identity and scope

- Branch: `repair/fm36-r-explicit-query-transport`.
- FM35 production base: `{cfg['base']}`.
- Original FM36 delivery: `{cfg['fm36_delivery']}`.
- Prospective repair and qualification commit: `{cfg['commit']}`.
- Frozen production tree: `{cfg['src']}`.
- Freeze SHA256: `{hashlib.sha256((ROOT/'FREEZE.json').read_bytes()).hexdigest()}`.
- The final delivery commit and bundle identity are in `PGM_FM36R_IDENTITY.json` and the external manifest. The final commit adds reporting only; its production tree equals this freeze.

The entire original FM36 archive is retained byte for byte. All 653 original archive members were rehashed against the original manifest. No original outcome is replaced. The combined coverage table below is explicitly a view joining accepted original rows with the ten new repair rows; it is not a claim that all 32 requests were rerun.

## Production change

Explicit coordinate arrays now cross the public-controller/worker boundary through an owned compact-JSON file in the existing request temporary directory. Legacy inline `--queries` remains supported. Omitted, empty, ordered subset and explicit ALL requests retain their meanings, with original coordinate domains, duplicate rejection and source/query/plan binding enforced in the worker.

Serialization polls the existing deadline; launch admission is checked again afterwards. File admission refuses symlinks, nonregular files, oversized payloads, changes during reading, invalid JSON, invalid coordinates and binding mismatches. Reads are bounded by the admitted file size plus one byte. Partial writes remove their own file; complete files use existing accounted request cleanup. The RSS-headroom estimate reserves 4096 bytes plus 128 times serialized size; this is an admission estimate, not an allocator proof. Existing sampled process-tree memory enforcement remains the physical guard.

Changed production files are `src/pgm/runtime/attempts.py`, new `src/pgm/runtime/query_transport.py`, and `src/pgm/backends/worker.py`. Algorithms, planning, policies and contracts retain their FM35 tree/blob identities. No numerical method, selection rule, arithmetic precision, certificate threshold or request allowance changed.

## Targeted and installed checks

The targeted suite passed **171 tests** in 4.89 seconds. Coverage includes old argument-boundary sizes, inline/file equivalence, implicit/explicit/empty/order semantics, malformed and deeply nested payloads, duplicate/domain errors, source/query binding, incompatible transports, read/write deadlines, mutation while reading, FIFO/symlink refusal, memory admission, no-launch refusal and real-public-API cleanup. Existing query, execution-plan, runtime ownership/deadline and public-contract tests are included. This is the targeted suite, not a claim to have rerun the entire repository suite.

The installed candidate contains 182 Python files verified against source; the separately installed pinned predecessor contains 172 verified files. Research and benchmark imports are unavailable from the public probes. Independent unary factors published all 14,000 exact coordinates for a 123,781-byte query array and all 16,000 for a 141,781-byte array, crossing the original 131,072-byte per-argument boundary. All unary answers were exactly 1/4 or 3/4, with terminal ownership closure. These setup checks cost 2.969 and 3.458 owned seconds and are separate from primary results.

## Preservation controls

{ctable}

These are single frozen runs; elapsed-time differences are observations, not a statistical overhead claim. All four complete answer arrays, guarantees, source binding, query descriptors, method sequences, precision and exact arithmetic/visit ledgers matched the original records.

## Ten primary results

{ptable}

Every published coordinate was checked against the full unchanged independent reference interval with epsilon 1/200. Candidate interval geometry, coordinate set, guarantee, positive mass and source binding were checked separately. `REFERENCE_UNRESOLVED` never becomes a validated answer by overlap alone. Complete source/reference interval containment is recorded separately in `CHECKS.json`; point validation is not a replacement for the open numerical proof.

{boundtable}

Known endpoint subtotals are Promedas directed MPFR endpoints from actual returned ledgers. Other backends retain their own units; killed or missing work remains unknown and is never treated as zero. Forecast/quote bounds are never substituted for measured work. Raw attempt outcomes, projected workspace, operation forecasts, actual counts and timing/resource breakdowns are retained in `analysis/ROWS.json`, `ATTEMPTS.json` and each raw result.

## Twelve comparisons

Candidate rows below reuse the four frozen ALL requests; the other twelve rows are the requested comparison calls. The predecessor remains the unmodified pinned e6b865b build. libDAI uses the original qualified plain binary and unchanged JTREE/BP configurations. Its floating-point output is empirical accuracy evidence and carries no outward certificate.

{comptable}

Refusals and censored runs are retained. A fast refusal is not a matched-success speedup. The predecessor was not modified to remove its own transport limitation. The full configurations, query files, stdout/stderr, raw answers and process-tree receipts are preserved.

![Comparison outcomes and owned time](analysis/COMPARISON_TIMES.png)

## Accounting and original evidence

All 26 jobs reserved 122 seconds before launch under the 5,400-second cumulative owned cap. Actual charged owned time was **{s['ordinary_owned_s']:.9f} seconds**. Each public request retained its 120-second internal budget, 3,072 MiB public memory, 2,048 MiB portfolio workspace, epsilon 1/200, delta 0, deterministic mode and seed 1701. The outer cap remained 122 seconds, 3 GiB sampled every 20 ms. Setup, prospective saving and post-run analysis are separately recorded; no new reference inference was performed.

One early next-controller invocation while B96 was active was blocked by the existing-folder guard before creating another inference launch. The active request was not replayed. This administrative event is retained in `ADMIN_GUARD.json`. All 26 actual launches have terminal closure receipts; no abandoned or automatically rerun primary request is hidden.

The original FM36 record remains 16 complete / 14 independently validated requests, with its original interruption and transport failures intact. The labelled combined view is {s['combined_complete']}/32 complete and {s['combined_validated_complete']}/32 independently validated, with {s['combined_published']:,} published points. Per-profile coverage is below; B32 remains unresolved.

{table(['Profile','Combined complete','Combined validated'],[[p,str(v['complete'])+'/8',str(v['validated'])+'/8'] for p,v in s['combined_coverage'].items()])}

Combined A coverage is {s['combined_coverage']['A']['validated']}/8 independently validated. The original validated split-driver C96 focused result is retained. Together they satisfy the original empirical core target; this is bounded coverage, not milestone acceptance or a growing completion theorem. `QUERY_SAVINGS.json` gives the A96/A128 focused-versus-ALL numerical counts; their times come from different campaigns and transport versions and are not presented as a matched timing intervention.

## Explicitly open and review decision

1. **B32 independent reference gap: OPEN.** The original two completed B32 requests and their 2,056 coordinates remain REFERENCE_UNRESOLVED. This repair did not rerun or improve their references.
2. **Numerical-proof gap: OPEN.** The recurrent cancellation exponent induction and loop-level majorant obligation remain unclosed. Empirical point validation does not prove the advertised finite-precision theorem.
3. **Remaining numerical completion limits: retained.** Transport closure does not remove the three-cause workspace veto at 128, certificate-width limitations or runtime exhaustion.

The requested review is acceptance of this bounded transport repair and its frozen evidence. G2/G3 and production integration require Field Marshal decisions with the preceding gaps explicit. No push, merge or successor task was performed.

## Review files and reproduction

`PGM_FM36R_MANIFEST.json` gives the final archive and every member identity. The complete archive includes the final incremental git bundle, code patch, frozen inputs/tasks/predictions/environment, candidate/predecessor wheels, qualified comparator, unchanged references, all raw outcomes and ownership journals, targeted test logs/XML, installation checks, analysis scripts and tables, and the untouched original FM36 archive.

Apply `pgm-fm36r.bundle` in a repository containing the required FM35 base, check out the delivery branch/HEAD, and verify its source tree against the identity record. The archive's original nested evidence has root `FM36`; extract it under `fm36r/original` for standalone analysis, or keep the original workspace `fm36` alongside `fm36r`. Run `python research/promedas36r/analyze.py /path/to/fm36r` and `python research/promedas36r/report.py /path/to/fm36r` for derived reporting. Frozen paths are historical provenance; do not edit the original freeze to make a new inference campaign portable. Any rerun requires a separately recorded relocated environment and new receipts.
'''
    (ROOT/'PGM_FM36R_REPORT.md').write_text(text)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(2,2,figsize=(12,8),constrained_layout=True)
    colors=['#147d64','#667085','#d49a24','#5278b6']
    for ax,model in zip(axes.flat,['A064','C064','A128','C128']):
        rr=[next(x for x in rows if x['model']==model and x['scope']=='ALL' and x['arm']==arm) for arm in ['candidate','base','JTREE','BP']]
        times=[x['owned_wall_s'] for x in rr];bars=ax.barh(['Repair','Predecessor','JTREE','BP'],times,color=colors)
        for bar,x in zip(bars,rr):
            names={'BACKEND_REFUSED':'refused','EXECUTION_DEADLINE':'timeout','MEMORY_REFUSED':'memory refusal','QUERY_TRANSPORT_E2BIG':'argument-size failure','THREE_WORKSPACE_AFTER_RARE_WIDTH':'workspace limit after width refusal'}
            label=('complete; points validated' if x['accuracy_status']=='VALIDATED' else 'complete; '+x['accuracy_status'].lower()) if x['complete'] else names.get(x['limiting_mechanism'],x['limiting_mechanism'].lower())
            ax.text(1.5,bar.get_y()+bar.get_height()/2,f"{x['owned_wall_s']:.2f}s | {label}",va='center',fontsize=8,color='black',bbox=dict(facecolor='white',alpha=.85,edgecolor='none',pad=.5))
        ax.set_xlim(0,126);ax.axvline(120,color='#888',linestyle=':',linewidth=1);ax.invert_yaxis();ax.set_title(model+' explicit ALL');ax.set_xlabel('Owned seconds; refusal is not successful work')
    fig.suptitle('FM36-R fixed comparisons — 120 s internal / 122 s owned limits\nBP points are independently checked; BP supplies no outward certificate',fontsize=12)
    for ext in ['png','svg']:fig.savefig(ROOT/'analysis'/('COMPARISON_TIMES.'+ext),dpi=150)
    plt.close(fig)
    print('Report and comparison plots created.')

if __name__=='__main__':main()
