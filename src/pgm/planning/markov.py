"""Predetermined, contract-dependent checkpoint plans for a checked chain.

No draw is inspected here. Risks are fixed prospectively and certificates are
still checked independently at completed checkpoints. Work rates are forecasts.
"""
from dataclasses import dataclass
from fractions import Fraction as F
from .computation import PlanRefused


@dataclass(frozen=True, slots=True)
class CheckpointPlan:
    checkpoints: tuple
    risks: tuple
    first_sufficient: int | None
    record: dict


def plan_checkpoints(*, policy, available_seconds, rate, burn_in, paid_seconds,
                     return_seconds, certificate_seconds, epsilon, coordinates,
                     gap, delta_sample, beta, rho, limit, fixed_count, poll=lambda:None):
    from ..algorithms.response import markov_certificate as M
    if rate <= 0 or coordinates < 1 or not 0 < epsilon <= 1:
        raise PlanRefused('INVALID_PLAN','invalid Markov planning contract')
    # Startup, recognition, witness and chain construction have been paid.
    # Remaining burn-in and final checking/publication are included separately.
    sampling=max(0.,available_seconds-return_seconds-certificate_seconds-burn_in/rate)
    floor=int(sampling*rate); sufficient=None; checks=0
    if policy == 'fixed':
        checkpoints=M.checkpoint_plan(floor,fixed_count) if floor>0 else []
    elif policy == 'revised':
        first=-(-floor//8) if floor>0 else 0
        if first:
            risk=M.checkpoint_risks('revised',delta_sample,1)[0]
            def fits(n):
                nonlocal checks
                poll();checks+=1
                return M.radius_upper(n,coordinates,risk,gap)<=epsilon
            if fits(first):
                low,high=1,first
                while low<high:
                    mid=(low+high)//2
                    if fits(mid):high=mid
                    else:low=mid+1
                sufficient=first=low
        checkpoints=M.checkpoint_plan_revised(first,rho,limit) if first else []
    else:
        raise PlanRefused('INVALID_PLAN','unknown checkpoint policy')
    risks=M.checkpoint_risks(policy,delta_sample,len(checkpoints)) if checkpoints else []
    poll()
    record=dict(schema='pgm.markov-checkpoint-plan/1',policy=policy,N_floor=floor,
        N_1=checkpoints[0] if checkpoints else 0,plan=checkpoints,delta_j=[str(d) for d in risks],
        beta=str(beta),delta_sample=str(delta_sample),risk_sum=str(sum(risks,F(0))),
        epsilon=str(epsilon),coordinates=coordinates,gap=str(gap),rate_steps_per_s=rate,
        first_sufficient_within_initial_window=sufficient,certificate_price_checks=checks,
        cost=dict(already_paid_s=paid_seconds,burn_in_forecast_s=burn_in/rate,
            sampling_window_s=sampling,certificate_allowance_s=certificate_seconds,
            return_cleanup_allowance_s=return_seconds,
            accounting='all stages charged; rate and tail are forecasts, hard clocks authoritative'),
        rule='minimum sufficient first checkpoint when it fits the original first window; otherwise geometric progress',
        risk_rule='unchanged prospective checkpoint union bound')
    return CheckpointPlan(tuple(checkpoints),tuple(risks),sufficient,record)
