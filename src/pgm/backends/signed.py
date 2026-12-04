"""Consume a preselected original-model signed-evidence plan.

No closure, order search, recovery selection or unrelated engine import occurs
here. Recognition independently checks the supplied source parameters; the
query schedule must be consumed unchanged. Publication uses the ordinary worker
and parent validators and owned-process deadline protocol.
"""
import time
from fractions import Fraction
from .base import remaining
from ..runtime.deadlines import publication_reserve
from ..validation.publication import AdapterRefused
from ..algorithms.block import signed_evidence as S
from ..planning.competition import WORKSPACE_CAP
from ..runtime import observations


def run(bound, context, problem, instructions):
    deadline = context.deadline-publication_reserve(remaining(context.deadline))
    queries = tuple(q for q in problem.requested_coordinates if q[0] not in bound.evidence)
    phases = {}; start = time.monotonic()
    try:
        observations.emit('signed.recognition.begin')
        plan = S.recognize(bound.model, queries, bound.binding, deadline,
                           query_instructions=instructions)
        observations.emit('signed.recognition.end')
        phases['evidence_parameter_check'] = time.monotonic()-start
        rss = S.rss_bytes_now()
        workspace = max(0, min(WORKSPACE_CAP, context.memory_bytes-(160 << 20)-rss))
        start = time.monotonic()
        masses = S.execute(plan, deadline, workspace)
        phases['evidence_expansion'] = time.monotonic()-start
        start = time.monotonic()
        grid = max(40, (context.epsilon.denominator//context.epsilon.numerator).bit_length())
        values = S.dyadic_rows(masses, queries, grid_log2=grid, deadline=context.deadline,
                              exact=context.mode=='exact')
        rows = [dict(var=v, state=a, **{k:str(x) if k != 'guarantee' else x for k,x in values[i].items()})
                for i,(v,a) in enumerate(queries)]
        phases['evidence_output'] = time.monotonic()-start
        remaining(context.deadline)
        return dict(outcome='COMPLETE', binding=bound.binding, answers=rows,
            positive_mass_witness=True, Z=str(Fraction(masses.Znum, masses.D)),
            phases_s=phases, mechanism=dict(route='signed_evidence_expansion',
                planned_before_dispatch=True, evidence_expansion=dict(status='APPLIED',
                **masses.stats, recognition_s=plan.recognition_s, workspace_budget_bytes=workspace,
                rss_at_admission_bytes=rss, consumed_plan_fingerprint=plan.query_plan.fingerprint)))
    except S.ZeroEvidence:
        return dict(outcome='ZERO_EVIDENCE', binding=bound.binding, answers=[],
                    positive_mass_witness=False, mechanism=dict(route='signed_evidence_expansion'))
    except (S.RecognitionRefused,S.DeadlineRefused) as error:
        raise AdapterRefused('DEADLINE', str(error)) from error
    except S.ResourceRefused as error:
        raise AdapterRefused('MEMORY', str(error)) from error
    except (S.NotApplicable,S.InvariantFailure,ValueError) as error:
        raise AdapterRefused('CERTIFICATE_DEFECT', str(error)) from error
