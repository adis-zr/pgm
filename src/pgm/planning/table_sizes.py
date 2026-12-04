"""Measured mini-bucket table selection; forecasts never certify answers.

The finite cap/risk inventory is fixed before sampling. Each instruction binds
one physical elimination program and one fresh confidence sequence. Executing
workers report observations; only this planner selects a different table.
"""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import json
import math

from .elimination import dense_traffic


def fingerprint(value):
    return sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


@dataclass(frozen=True)
class TableInstruction:
    index: int
    cap: int
    risk: Fraction
    program: object
    memory: dict
    record: dict

    def verify(self, problem, retained_recovery_bytes=0, retained_incumbent_bytes=0):
        identity={k:v for k,v in self.record.items() if k!='fingerprint'}
        if (fingerprint(identity)!=self.record['fingerprint'] or identity['problem']!=problem
                or identity['program']!=self.program.fingerprint or identity['cap']!=self.cap
                or identity['delta']!=str(self.risk) or identity['slot']!=self.index
                or identity.get('retained_recovery_bytes',0)!=retained_recovery_bytes
                or identity.get('retained_incumbent_bytes',0)!=retained_incumbent_bytes
                or self.program.cap!=self.cap or self.memory.get('program') is not self.program
                or self.memory.get('metadata_bytes')!=self.program.metadata_bytes
                or any(self.memory.get(k)!=v for k,v in self.program.memory.items())):
            raise ValueError('table instruction identity mismatch')


def remaining_sampling(*, draws, variance, mean_weight, epsilon, numerical_error,
                       alpha, batch, batch_seconds, check_seconds, width=None):
    """Variance/range planning estimate for bounded weighted-ratio observations.

    This plug-in forecast is neither a confidence bound nor a proof of difficulty.
    A zero/invalid normalizer observation remains unknown. The linear range term
    prevents an observed zero variance from implying zero future sampling.
    """
    gap=epsilon-numerical_error
    if (draws<=0 or not math.isfinite(mean_weight) or mean_weight<=0 or gap<=0
            or not 0<alpha<1 or not math.isfinite(variance) or variance<0):
        return dict(status='unknown', remaining_s=None, reason='uninformative moments or numerical floor')
    logterm=math.log(2/alpha)
    scale=mean_weight*gap
    if scale<=0:return dict(status='unknown',remaining_s=None,reason='forecast scale underflow')
    # Sequential division and multiplication saturate to infinity instead of
    # underflowing a squared denominator or raising on a large squared ratio.
    moment_target=logterm*(2*(variance/scale)/scale+3/scale)
    target=moment_target
    if width is not None and math.isfinite(width) and width>2*epsilon:
        ratio=width/(2*epsilon)
        target=max(target,draws*ratio*ratio)
    if not math.isfinite(target):return dict(status='unknown', remaining_s=None, reason='unbounded forecast')
    batches=max(1,math.ceil(max(0,target-draws)/batch))
    remaining=batches*(batch_seconds+check_seconds)
    if not math.isfinite(remaining):return dict(status='unknown',remaining_s=None,reason='forecast time overflow')
    return dict(status='forecast', remaining_s=remaining,
                target_draws=math.ceil(target), remaining_batches=batches,
                certificate_work_factor=max(1.,target/max(1.,moment_target)),
                mean_weight=mean_weight,residual_variance=variance,
                includes='measured whole batches and checks; variance and bounded-range terms',
                certificate_input=False)


def ideal_sampling_forecast(*, absolute_deviation, epsilon, alpha, batch,
                            batch_seconds, check_seconds, certificate_work_factor=1.):
    """Optimistic fresh-stage forecast from the current weighted pilot.

    For a fixed response, every importance proposal has normalized residual
    second moment at least (E_p |f-mu|)^2 (Cauchy--Schwarz). The input here is a
    pilot estimate, not that population quantity. Neither it nor this runtime
    forecast is a certified lower bound. Use ideal cap ratio one, zero numerical
    error and current measured draw/check cost; no old draws count in the target.
    """
    if (not math.isfinite(absolute_deviation) or not 0<=absolute_deviation<=1
            or not epsilon>0 or not 0<alpha<1
            or not math.isfinite(certificate_work_factor) or certificate_work_factor<1):
        return dict(status='unknown', fresh_s=None)
    scale=absolute_deviation/epsilon
    target=certificate_work_factor*math.log(2/alpha)*(2*scale*scale+3/epsilon)
    if not math.isfinite(target):return dict(status='unknown',fresh_s=None)
    batches=max(1,math.ceil(target/batch))
    seconds=batches*(batch_seconds+check_seconds)
    if not math.isfinite(seconds):return dict(status='unknown',fresh_s=None)
    return dict(status='pilot forecast',fresh_s=seconds,target_draws=math.ceil(target),
        absolute_deviation=absolute_deviation,ideal_normalizer_ratio=1,
        variance_floor_estimate=absolute_deviation*absolute_deviation,
        certificate_work_factor=certificate_work_factor,
        draw_cost='current measured batch and check cost',certificate_input=False,
        limitation='estimated population moment and runtime; not a certified lower bound')


class TableChooser:
    def __init__(self, *, scopes, cards, maximum, ladder, delta, problem,
                 base_bytes, usable_bytes, recovery_bytes, batch_bytes,
                 compile_program, clock, deadline, forced_cap=None, full_risk=False,
                 exact_targets=None, exact_tile_bytes=0, exact_headroom_bytes=0,
                 sampling_permitted=True):
        self.caps=tuple(sorted(set([maximum]+[c for c in ladder if c<maximum])))
        if forced_cap is not None and forced_cap not in self.caps:raise ValueError('forced cap outside frozen ladder')
        if full_risk and forced_cap is None:raise ValueError('full stage risk requires one forced arm')
        self.risks=tuple((Fraction(delta) if cap==forced_cap else Fraction(0)) if full_risk else Fraction(delta)/len(self.caps) for cap in self.caps)
        self.scopes=scopes;self.cards=cards;self.problem=problem
        self.base=base_bytes;self.usable=usable_bytes;self.recovery=recovery_bytes;self.batch_bytes=batch_bytes
        self.compile=compile_program;self.clock=clock;self.deadline=deadline
        self.forced=forced_cap;self.current=None;self.next_check=None;self.current_work=None
        self.rejected=set();self.stages=[];self.lookahead=None;self.retained_recovery=0
        self.exact_targets=exact_targets
        self.exact_tile_bytes=exact_tile_bytes;self.exact_headroom_bytes=exact_headroom_bytes
        self.no_future_exact=False
        self.sampling_permitted=sampling_permitted
        self.retained_incumbent=0; self.pending=None
        self.exploration=None; self.incumbent_sampling_s=0.
        self.log=dict(schema='pgm.block-table-chooser/1',problem=problem,caps=list(self.caps),
            risk=dict(frozen_before_first_draw=True,slots=[str(x) for x in self.risks],
                      allocated_total=str(Fraction(delta) if full_risk else sum(self.risks)),
                      request_block_delta=str(delta),forced_full_risk=full_risk,
                      samples='fresh per stage; no prefix reuse or outcome-dependent risk refunds'),
            decisions=[],counts={k:0 for k in ('cost_decided','vetoed','priced_experiment','default_order')},
            stages=self.stages,planning_s=0.,
            limitation='cost forecasts, not certified runtime or hindsight optimality')
        self.log['sampling_permitted']=sampling_permitted

    def pilot(self, *, retained_bytes, sampling_s):
        """Freeze one exploration account after the first usable pilot.

        A paused incumbent's certificate, sampler, response scratch and cache
        remain owned. The shared source/recovery packet is charged separately.
        """
        if type(retained_bytes) is not int or retained_bytes < 0:
            raise ValueError('invalid incumbent memory charge')
        self.retained_incumbent=retained_bytes; self.lookahead=None
        self.incumbent_sampling_s=max(0., sampling_s-self.current_stage().get('sampling_already_charged_s',0.))
        if self.exploration is None:
            now=self.clock()
            self.exploration=dict(frozen_monotonic=now, fraction='1/4',
                limit_s=max(0., self.deadline-now)/4, spent_s=0., held_sampling_s=0.,
                guard_overshoot_s=0., includes='future planning, challenger build/preparation/pilot/check, discarded incumbent sampling',
                bound='one cooperative guard overshoot beyond the fixed account; no runtime or regret theorem')
            self.log['exploration']=self.exploration

    def charge(self, seconds):
        if self.exploration is not None:
            self.exploration['spent_s']+=max(0., seconds)
            self.exploration['guard_overshoot_s']=max(0., self.exploration['spent_s']-self.exploration['limit_s'])

    def exploration_left(self):
        if self.exploration is None:return math.inf
        return max(0., self.exploration['limit_s']-self.exploration['spent_s']-self.incumbent_sampling_s)

    def resolve_upgrade(self, *, usable, seconds, reason=None):
        if self.pending is None:raise ValueError('no pending table transaction')
        old,work,next_check,old_stage,old_bytes=self.pending
        new_stage=self.stages[-1]
        self.charge(seconds)
        if usable:
            self.charge(self.incumbent_sampling_s)
            old_stage.update(end_reason='upgrade', discarded_samples=old_stage['draws'])
            new_stage.update(transaction='committed',sampling_already_charged_s=new_stage.get('pilot_sampling_s',0.))
        else:
            self.rejected.add(self.current.index)
            new_stage.update(transaction='aborted', refusal=reason)
            self.current,self.current_work,self.next_check=old,work,next_check
            self.retained_incumbent=old_bytes
            old_stage.setdefault('resumptions',[]).append(dict(after_slot=new_stage['instruction']['slot'],
                draws=old_stage['draws'], delta=old.record['delta'], reason=reason))
            old_stage['end_reason']='resumed'
        if self.exploration is not None:self.exploration['held_sampling_s']=0.
        self.pending=None;self.lookahead=None

    def current_stage(self):
        return next(s for s in reversed(self.stages) if s['instruction']['fingerprint']==self.current.record['fingerprint'])

    def needs_forecast(self, draws, batch):
        """Do not buy planning after the experiment account has closed."""
        available=(self.forced is None and
            any(i not in self.rejected for i in range(self.current.index+1,len(self.caps)))
            and self.exploration_left()>0)
        if not available:
            self.next_check=max(draws+batch,2*draws)
            if self.exploration_left()<=0 and not self.log.get('exploration_closed'):
                self.log['exploration_closed']=True
                self.decision('vetoed','exploration_budget_exhausted',exploration=dict(self.exploration or {}))
        return available

    def decision(self,kind,action,**facts):
        self.log['counts'][kind]+=1
        self.log['decisions'].append(dict(kind=kind,action=action,**facts))

    def prepare(self,index):
        if self.lookahead is not None and self.lookahead[0]==index:return self.lookahead[1:]
        self.lookahead=None
        start=self.clock()
        try:
            p=self.compile(self.scopes,self.cards,self.caps[index],min(self.deadline,start+self.exploration_left()))
        finally:
            elapsed=max(0.,self.clock()-start);self.log['planning_s']+=elapsed;self.charge(elapsed)
        construct=self.base+self.retained_recovery+self.retained_incumbent+p['metadata_bytes']+p['forward_bytes']+p['peak_step_bytes']
        pac=self.base+self.retained_incumbent+p['metadata_bytes']+p['log_bytes']+p['sampler_row_bytes']+self.recovery+self.batch_bytes
        entries,groups=dense_traffic(p['program'])
        # Reserve the compiler's bounded 64 MiB metadata workspace while the
        # current stage remains live. At most one future program is retained.
        work=dict(construct_peak=construct,pac_peak=pac,entries=entries,groups=groups,
                  lookahead_metadata_allowance=64<<20,retained_incumbent_bytes=self.retained_incumbent,
                  fits_memory=max(construct,pac)+(64<<20)<=self.usable)
        self.lookahead=(index,p,work)
        return p,work

    def bind(self,index,p,work,kind,reason,**facts):
        identity=dict(schema='pgm.block-table-stage/1',slot=index,cap=self.caps[index],
            delta=str(self.risks[index]),problem=self.problem,program=p['program'].fingerprint,
            retained_recovery_bytes=self.retained_recovery,
            retained_incumbent_bytes=self.retained_incumbent,
            parent=self.current.record['fingerprint'] if self.current else None,
            reason=reason,decision_kind=kind,observations=facts)
        record=dict(identity,fingerprint=fingerprint(identity))
        instruction=TableInstruction(index,self.caps[index],self.risks[index],p['program'],p,record)
        if self.current is not None:
            if self.pending is not None:raise ValueError('nested table transaction')
            self.pending=(self.current,self.current_work,self.next_check,self.current_stage(),self.retained_incumbent)
            if self.exploration is not None:self.exploration['held_sampling_s']=self.incumbent_sampling_s
        self.current=instruction;self.current_work=work;self.next_check=None;self.lookahead=None
        self.stages.append(dict(instruction=record,work=work,draws=0,construction_s=None,preparation_s=None))
        self.decision(kind,'select',cap=instruction.cap,fingerprint=record['fingerprint'],**facts)
        return instruction

    def first(self):
        indices=[self.caps.index(self.forced)] if self.forced is not None else range(len(self.caps))
        for index in indices:
            p=w=None;self.lookahead=None
            p,w=self.prepare(index)
            if w['fits_memory']:
                if not self.sampling_permitted and p['splits']:
                    self.decision('vetoed','sampling_not_permitted',cap=self.caps[index],splits=p['splits'])
                    continue
                return self.bind(index,p,w,'default_order','forced table' if self.forced is not None else 'small admitted construction; no cost observations yet')
            self.rejected.add(index);self.decision('vetoed','memory',cap=self.caps[index],**w)
        return None

    def retain_recovery(self, plan):
        if not 0<=plan.retained_bytes<=self.recovery:raise ValueError('unadmitted retained recovery')
        self.retained_recovery=plan.retained_bytes;self.lookahead=None
        self.log['retained_recovery']=plan.record()

    def ready(self,construction_s,preparation_s,batch,*,reusable_preparation_s=0.):
        self.current_stage().update(construction_s=construction_s,preparation_s=preparation_s,
            revision_preparation_s=max(0.,preparation_s-reusable_preparation_s),
            reusable_preparation_s=reusable_preparation_s)
        self.next_check=batch

    def future_exact(self, first_index, remaining, facts):
        """A proposal-only veto must not hide a later affordable exact program.

        Only separator-only questions without an additional crosscheck expose
        a fully inventoried exact recovery here. Interior/crosscheck work is
        deliberately unknown, not priced as free. At most one future program
        remains live; skipped confidence slots are neither spent nor refunded.
        """
        if self.exact_targets is None or self.no_future_exact:return None
        old=self.current_work;stage=self.current_stage();self.lookahead=None
        block_bytes=8*sum(math.prod(self.cards[v] for v in scope) for scope in self.scopes)
        found=False
        for index in range(first_index,len(self.caps)):
            p=w=None;self.lookahead=None
            p,w=self.prepare(index)
            if p['splits']:continue
            found=True
            priced_at=self.clock()
            # Full reverse is an upper work inventory even for a smaller query.
            reverse_entries=sum((2*len(g.inputs)+4)*g.volume
                for step in p['program'].steps for g in step.groups)
            separator_entries=sum(2*min(math.prod(self.cards[u] for u in sc)
                for sc in self.scopes if v in sc)+48*self.cards[v] for v in self.exact_targets)
            entries=w['entries']+reverse_entries+separator_entries
            groups=2*w['groups']+len(self.exact_targets)
            seconds=stage['construction_s']*max(entries/max(1,old['entries']),groups/max(1,old['groups']))
            seconds+=stage['revision_preparation_s']
            peak=(self.base+self.retained_recovery+self.retained_incumbent+p['metadata_bytes']+p['sampler_row_bytes']
                +p['reverse_live_bytes']+p['forward_bytes']+self.exact_tile_bytes
                +block_bytes+self.exact_headroom_bytes)
            available=max(0.,self.deadline-self.clock())
            detail=dict(cap=self.caps[index],forward_reverse_entries=entries,groups=groups,
                separator_targets=len(self.exact_targets),peak_bytes=peak,forecast_s=seconds,
                available_s=available,includes='forward, full reverse, separator recovery, measured preparation; publication has the existing owned reserve',
                unknown='numerical success; seconds are a forecast')
            elapsed=max(0.,self.clock()-priced_at);self.log['planning_s']+=elapsed;self.charge(elapsed)
            if w['fits_memory'] and peak<=self.usable and seconds<min(remaining,available,self.exploration_left()):
                build=stage['construction_s']*max(w['entries']/max(1,old['entries']),w['groups']/max(1,old['groups']))
                return self.bind(index,p,w,'priced_experiment','later unsplit program may remove sampling',
                    **dict(facts,next_cap=self.caps[index],risk_slot=index,
                        next_build_forecast_s=build,next_preparation_forecast_s=max(0.,seconds-build),
                        next_pilot_check_forecast_s=0.,available_s=available,
                        next_variance='no sampling if numerical exact recovery succeeds',
                        replaced_sampling_candidate=facts,exact_recovery_forecast=detail))
            self.decision('vetoed','future_exact_unaffordable',**detail)
        self.no_future_exact=not found
        return None

    def consider(self, *, draws, batch, batch_seconds, check_seconds, forecast,
                 ideal_forecast=None):
        self.current_stage()['draws']=draws
        if self.next_check is None or draws<self.next_check:return None
        self.next_check=max(draws+batch,2*draws)
        if self.forced is not None:return None
        if self.exploration_left()<=0:
            self.decision('vetoed','exploration_budget_exhausted',cap=self.current.cap,
                exploration=dict(self.exploration or {}));return None
        indices=[i for i in range(self.current.index+1,len(self.caps)) if i not in self.rejected]
        if not indices:return None
        index=indices[0];p,w=self.prepare(index)
        if not w['fits_memory']:
            self.rejected.add(index);self.decision('vetoed','upgrade_memory',cap=self.caps[index],**w);return None
        old=self.current_work;stage=self.current_stage()
        # Every coefficient comes from the current completed construction.
        # Scaling by both traffic and group work retains fixed group overhead.
        scale=max(w['entries']/max(1,old['entries']),w['groups']/max(1,old['groups']))
        build=stage['construction_s']*scale
        prep_scale=max(1.,(p['log_bytes']+p['sampler_row_bytes'])/max(1,self.current.memory['log_bytes']+self.current.memory['sampler_row_bytes']))
        prep=stage['revision_preparation_s']*prep_scale
        pilot=batch_seconds+check_seconds
        remaining=forecast.get('remaining_s');available=max(0.,self.deadline-self.clock())
        facts=dict(after_draws=draws,current_cap=self.current.cap,next_cap=self.caps[index],
                   next_build_forecast_s=build,next_preparation_forecast_s=prep,
                   next_pilot_check_forecast_s=pilot,current_remaining=forecast,available_s=available,
                   already_paid_construction_s=stage['construction_s'],
                   next_variance='unknown',risk_slot=index,
                   ideal_sampling_forecast=ideal_forecast)
        if build+prep+pilot>=self.exploration_left():
            self.decision('vetoed','exploration_budget',**facts,exploration_remaining_s=self.exploration_left());return None
        if remaining is not None and build>=remaining:
            self.decision('vetoed','build_cannot_repay_forecast',**facts);return None
        if build+prep+pilot>=available or (remaining is not None and build+prep+pilot>=remaining):
            self.decision('vetoed','complete_experiment_does_not_fit',**facts);return None
        ideal=(ideal_forecast or {}).get('fresh_s')
        # An unsplit next table may return an exact answer with no sampling.
        # The pilot forecast cannot veto that opportunity on sampling grounds.
        if p['splits'] and remaining is not None and ideal is not None and build+prep+ideal>=remaining:
            self.decision('vetoed','ideal_sampling_does_not_repay_forecast',**facts)
            # Drop the immediate program before compiling a farther one: the
            # current execution has reserved only one future metadata workspace.
            p=w=None;self.lookahead=None
            return self.future_exact(index+1,remaining,facts)
        return self.bind(index,p,w,'priced_experiment','possible payback; new variance unknown',**facts)

    def complete(self,draws):
        self.current_stage()['draws']=draws
        self.decision('cost_decided','sufficient_certificate',cap=self.current.cap,draws=draws)
