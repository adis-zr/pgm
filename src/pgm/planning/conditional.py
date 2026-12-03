"""Question-dependent conditional-bound dependency and execution schedules.

Prepared domains and adjacency already carry the global positive-support
witness. Removing a local update never removes that global obligation.
"""
from dataclasses import dataclass
from hashlib import sha256
from .computation import PlanRefused


@dataclass(frozen=True, slots=True)
class ConditionalPlan:
    binding: tuple
    initial: tuple
    sweeps: tuple
    work: tuple
    metadata_bytes: int
    fingerprint: str

    def bind(self, domains, adjacency, observed, targets, passes):
        binding = _binding(domains,adjacency,observed,targets,passes)
        identity = (self.binding,self.initial,self.sweeps,self.work,self.metadata_bytes)
        if binding != self.binding or sha256(repr(identity).encode()).hexdigest() != self.fingerprint:
            raise PlanRefused('INVALID_PLAN','conditional computation plan changed')

    def record(self):
        return dict(schema='pgm.conditional-plan/1',fingerprint=self.fingerprint,
            initial_variables=len(self.initial), refinement_variables=[len(s) for s in self.sweeps],
            initial_work=sum(self.work[v] for v in self.initial),
            refinement_work=[sum(self.work[v] for v in s) for s in self.sweeps],
            work_units='domain-pair times neighbor-state visits; rational bit work not inferred',
            metadata_bytes=self.metadata_bytes,global_positive_support='retained',
            fallbacks=['reciprocal odds','full product odds on BITS refusal at unchanged limits'])


def _binding(domains,adjacency,observed,targets,passes):
    return (tuple(tuple(d) for d in domains),tuple(tuple(a) for a in adjacency),
            tuple(sorted(observed)),tuple(targets),passes)


def compile_conditional(domains, adjacency, observed, targets, passes, *, poll=lambda:None,
                        reserve=lambda n:None):
    if not 0 <= passes <= 3 or len(domains) != len(adjacency):
        raise PlanRefused('INVALID_PLAN','invalid conditional planning inputs')
    # Reserve before building the closure, binding and immutable instructions.
    metadata=4096+512*len(domains)+64*sum(map(len,domains))+64*sum(map(len,adjacency))
    reserve(metadata)
    requested=set(targets)-set(observed); closures=[requested]
    for _ in range(passes):
        selected=set(closures[-1])
        for v in closures[-1]:
            poll();selected.update(adjacency[v])
        closures.append(selected-set(observed))
    costs=tuple(len(d)**2*sum(len(domains[u]) for u in adjacency[v])
                for v,d in enumerate(domains))
    key=lambda v:(v not in requested,costs[v],v)
    initial=tuple(sorted(closures[-1],key=key))
    # A synchronous pass reads only the previous boxes. A helper outside the
    # remaining query radius cannot influence any requested final box.
    sweeps=tuple(tuple(sorted(closures[r],key=key)) for r in reversed(range(passes)))
    binding=_binding(domains,adjacency,observed,targets,passes)
    identity=(binding,initial,sweeps,costs,metadata)
    poll()
    return ConditionalPlan(*identity,sha256(repr(identity).encode()).hexdigest())
