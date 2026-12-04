"""Query-owned recovery for exact signed evidence expansion.

The complete evidence sum is mandatory. Only requested root numerators and
prefixes ending at requested accumulators are scheduled. Prices count executed
arithmetic, not seconds or a statistical certificate.
"""
from dataclasses import dataclass, replace
from hashlib import sha256
import time


def _digest(value):
    return sha256(repr(value).encode()).hexdigest()


def source_identity(source):
    return _digest((source.n, tuple(source.roots), tuple(sorted(source.priors.items())),
                    tuple(source.findings), tuple(source.leaks),
                    tuple(tuple(c) for c in source.chains),
                    tuple(tuple(c) for c in source.coeff),
                    tuple(sorted(source.gates.items())), tuple(sorted(source.ev.items())),
                    tuple(sorted(source.binding.items())), tuple(source.root_den),
                    source.global_den))


@dataclass(frozen=True, slots=True)
class EvidenceQueryPlan:
    source: str
    coordinates: tuple
    variables: tuple
    root_indices: tuple
    # One (finding index, exact necessary chain prefix, requested gates) record.
    prefixes: tuple
    subsets: int
    root_updates: int
    prefix_steps: int
    gate_updates: int
    correction_updates: int
    descriptor_bytes: int
    fingerprint: str = ''

    def identity(self):
        return (self.source, self.coordinates, self.variables, self.root_indices,
                self.prefixes, self.subsets, self.root_updates, self.prefix_steps,
                self.gate_updates, self.correction_updates, self.descriptor_bytes)

    def validate(self, source):
        if self.source != source_identity(source) or self.fingerprint != _digest(self.identity()):
            raise ValueError('signed evidence query plan/source identity changed')

    def record(self):
        return dict(schema='pgm.signed-evidence-query-plan/1', fingerprint=self.fingerprint,
                    source=self.source, requested_variables=len(self.variables),
                    root_numerators=len(self.root_indices),
                    prefix_chains=len(self.prefixes),
                    gate_numerators=sum(len(gs) for _, _, gs in self.prefixes),
                    global_subsets=self.subsets, root_recovery_updates=self.root_updates,
                    prefix_steps=self.prefix_steps, gate_recovery_updates=self.gate_updates,
                    terminal_correction_updates=self.correction_updates,
                    descriptor_bytes=self.descriptor_bytes,
                    global_obligation='all evidence and every root retained; Z > 0 before any answer')


def compile_evidence_query(source, queries, *, deadline):
    def poll():
        if time.monotonic() >= deadline:
            raise TimeoutError('signed evidence query planning deadline')
    poll()
    coordinates = tuple((v, a) for v in range(source.n) if v not in source.ev
                        for a in range(2)) if queries is None else tuple(tuple(q) for q in queries)
    for q in coordinates:
        poll()
        if (len(q) != 2 or any(type(x) is not int for x in q)
                or not 0 <= q[0] < source.n or q[1] not in (0, 1) or q[0] in source.ev):
            raise ValueError('invalid original signed-evidence query')
    if len(set(coordinates)) != len(coordinates):
        raise ValueError('duplicate original signed-evidence query')
    variables = tuple(sorted({v for v, _ in coordinates})); wanted = frozenset(variables)
    root_indices = tuple(i for i, r in enumerate(source.roots) if r in wanted)
    prefixes = []
    for j, chain in enumerate(source.chains):
        poll()
        selected = []
        last = -1
        for i, (g, _, _) in enumerate(chain):
            if i % 256 == 0: poll()
            if g is not None and g in wanted:
                selected.append(g); last = i
        if selected:
            prefixes.append((j, tuple(chain[:last+1]), tuple(selected)))
    subsets = 1 << len(source.findings)
    root_updates = subsets * len(root_indices)
    prefix_steps = (subsets // 2) * sum(len(chain) for _, chain, _ in prefixes)
    gate_updates = (subsets // 2) * sum(len(gs) for _, _, gs in prefixes)
    corrections = (subsets // 2) * len(prefixes)
    # References plus new tuple/set/hash containers; rational values are owned
    # by the recognized source plan and are not copied into this schedule.
    metadata = (4096 + 128 * len(coordinates) + 96 * len(variables)
                + 256 * len(prefixes) + 96 * sum(len(c) for _, c, _ in prefixes))
    plan = EvidenceQueryPlan(source_identity(source), coordinates, variables,
        root_indices, tuple(prefixes), subsets, root_updates, prefix_steps,
        gate_updates, corrections, metadata)
    poll()
    return replace(plan, fingerprint=_digest(plan.identity()))
