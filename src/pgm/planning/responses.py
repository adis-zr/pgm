"""Compile full-state indicator columns; sampled execution does no discovery."""
from dataclasses import dataclass
from hashlib import sha256
import numpy as np
from .computation import PlanRefused


@dataclass(frozen=True, slots=True)
class IndicatorPlan:
    groups: tuple
    width: int

    def fill(self, states, out):
        if out.ndim != 2 or out.shape[0] != states.shape[0] or out.shape[1] < self.width:
            raise PlanRefused('INVALID_PLAN', 'indicator output layout changed')
        rows = np.arange(states.shape[0])
        for source, start, card in self.groups:
            values = states[:, source]
            if np.any(values < 0) or np.any(values >= card):
                raise PlanRefused('INVALID_PLAN', 'sampled state outside indicator domain')
            out[rows, start + values] = 1.0


def compile_indicators(columns, cards, positions):
    groups = []; start = 0
    while start < len(columns):
        variable = columns[start][0]; card = cards[variable]
        if tuple(columns[start:start + card]) != tuple((variable, a) for a in range(card)):
            raise PlanRefused('INVALID_PLAN', 'indicator columns must contain full state rows')
        groups.append((positions[variable], start, card)); start += card
    return IndicatorPlan(tuple(groups), len(columns))


@dataclass(frozen=True, slots=True)
class DenseResponsePlan:
    """Physical column and lookup plan, shared by both PAC executors.

    Global weight lookups are mandatory even when every response of a block
    has retired. Only response columns can be omitted after publication.
    """
    width: int
    variables: int
    binding: tuple
    arrays: tuple
    indicators: IndicatorPlan
    metadata_bytes: int
    fingerprint: str

    def bind(self, masses, scopes, strides, positions, blockQ):
        if (self.binding != _dense_binding(masses, scopes, strides, positions, blockQ)
                or self.fingerprint != sha256(repr((self.width, self.variables,
                    self.binding, self.arrays, self.indicators, self.metadata_bytes)).encode()).hexdigest()):
            raise PlanRefused('INVALID_PLAN', 'dense response plan binding changed')

    def record(self):
        return dict(schema='pgm.dense-response-plan/1', fingerprint=self.fingerprint,
            coordinates=self.width, blocks=len(self.arrays[3]),
            source_index_terms=len(self.arrays[1]),
            mandatory_weight_lookups=len(self.arrays[3]),
            response_columns=sum(self.arrays[5]), metadata_bytes=self.metadata_bytes,
            normalizer_scope='all blocks, including blocks with retired responses')


def _dense_binding(masses, scopes, strides, positions, blockQ):
    return (tuple(a.size for a in masses), tuple(map(tuple, scopes)),
        tuple(tuple(sorted(s.items())) for s in strides), tuple(sorted(positions.items())),
        tuple((i, None if Q is None else Q.shape, sb is not None) for i,Q,_,sb in blockQ))


def compile_dense_responses(masses, scopes, strides, positions, blockQ, indicators,
                            width, *, conditional=(), byte_cap=None):
    """Bind fixed source indexing and complete response-column coverage."""
    n = len(masses)
    if (len(scopes) != n or len(strides) != n or type(width) is not int or width < 1
            or set(positions.values()) != set(range(len(positions)))):
        raise PlanRefused('INVALID_PLAN', 'invalid dense response source layout')
    starts = [0]*n; counts = [0]*n; kinds = [0]*n
    column = indicators.width; seen = set(); conditional = frozenset(conditional)
    for i,Q,_,sb in blockQ:
        if i in seen or not 0 <= i < n or sb is not None:
            raise PlanRefused('INVALID_PLAN', 'invalid dense response block inventory')
        seen.add(i)
        if Q is not None:
            if Q.ndim != 2 or Q.shape[0] != masses[i].size:
                raise PlanRefused('INVALID_PLAN', 'dense response source shape mismatch')
            starts[i] = column; counts[i] = Q.shape[1]; column += counts[i]
            kinds[i] = int(i in conditional)
    if seen != set(range(n)) or column != width or not conditional <= seen:
        raise PlanRefused('INVALID_PLAN', 'dense response column coverage mismatch')
    offsets = [0]; pos = []; st = []
    for scope,stride in zip(scopes,strides):
        for v in scope:
            if v not in positions or v not in stride or type(stride[v]) is not int or stride[v] < 1:
                raise PlanRefused('INVALID_PLAN', 'invalid dense response index')
            pos.append(positions[v]); st.append(stride[v])
        offsets.append(len(pos))
    arrays = tuple(map(tuple, (offsets,pos,st,[a.size for a in masses],starts,counts,
                              tuple(x for g in indicators.groups for x in g),kinds)))
    metadata = 4096 + 8*sum(map(len,arrays)) + 256*n
    if byte_cap is not None and metadata > byte_cap:
        raise PlanRefused('MEMORY', 'dense response tape metadata exceeds allowance')
    binding = _dense_binding(masses,scopes,strides,positions,blockQ)
    fingerprint = sha256(repr((width,len(positions),binding,arrays,indicators,metadata)).encode()).hexdigest()
    return DenseResponsePlan(width,len(positions),binding,arrays,indicators,metadata,fingerprint)
