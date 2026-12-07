"""Execute the scheduled portfolio with the original worker resource owners."""
import time

from .base import remaining
from ..algorithms.promedas import rare_causes as C
from ..algorithms.promedas.execute import execute
from ..planning.promedas import consume, PROCESS_HEADROOM
from ..runtime.deadlines import publication_reserve
from ..runtime.progress import checkpoint, phase
from ..validation.publication import AdapterRefused


def run(bound, context, problem, instruction):
    deadline = context.deadline - publication_reserve(remaining(context.deadline))
    started = time.monotonic()
    try:
        phase('promedas.recognition')
        family = C.recognize(bound.model, deadline)
        plan = consume(instruction, problem, family)
        C.poll(deadline)
    except C.Refused as error:
        raise AdapterRefused(str(error).split(':')[0], str(error)) from error
    except (KeyError, TypeError, ValueError) as error:
        raise AdapterRefused('BINDING', str(error)) from error
    import psutil
    rss = psutil.Process().memory_info().rss
    available = (context.memory_bytes - instruction['parent_reserved_bytes']
                 - max(rss, instruction['source_charge_bytes'] + problem.descriptor_charge_bytes)
                 - instruction['metadata_reserved_bytes'] - PROCESS_HEADROOM)
    peak = max((q.workspace_bytes for q in plan.quotes if q.method in plan.actions), default=0)
    if peak > available:
        raise AdapterRefused('MEMORY', 'portfolio peak exceeds remaining concurrent public memory')
    recognition_s = time.monotonic() - started

    def public(raw):
        # Observed rows belong to the public controller after the GLOBAL witness.
        rows = [r for r in raw['answers'] if r['variable'] not in bound.evidence]
        return dict(raw, answers=rows, binding=bound.binding,
            mechanism=dict(route='promedas_portfolio', planned_before_dispatch=True,
                consumed_plan_fingerprint=plan.fingerprint, family_source=family.source,
                problem_fingerprint=problem.fingerprint, risk_spent='0',
                workspace_budget_bytes=plan.memory_bytes, projected_peak_bytes=peak,
                rss_at_admission_bytes=rss, recognition_validation_s=recognition_s,
                portfolio_attempts=raw['attempts'], work=raw['work']))

    def commit(raw):
        phase('promedas.' + raw['phase'])
        if raw['positive_mass_witness']:
            checkpoint(public(raw))

    phase('promedas.execute')
    return public(execute(family, plan, deadline=deadline, on_commit=commit))
