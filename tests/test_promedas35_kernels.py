"""Run the original hostile/oracle FM32 controls against the promoted kernels.

The independently enumerated truth, cases and assertions are unchanged. Only
the implementation adapters change; historical test outcomes are not rewritten.
"""
import pytest
import test_promedas32_three as original
from pgm.algorithms.promedas import rare_causes, findings, three
from pgm.algorithms.promedas import plan, execute

globals().update({name: value for name, value in vars(original).items()
                  if name.startswith('test_')})


@pytest.fixture(autouse=True)
def promoted_implementation(monkeypatch):
    for name, value in dict(C=rare_causes, findings=findings, three=three,
                            compile=plan.compile, Plan=plan.Plan, Quote=plan.Quote,
                            path=plan.path, execute=execute.execute).items():
        monkeypatch.setattr(original, name, value)
