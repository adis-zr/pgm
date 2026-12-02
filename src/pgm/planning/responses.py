"""Compile full-state indicator columns; sampled execution does no discovery."""
from dataclasses import dataclass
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
