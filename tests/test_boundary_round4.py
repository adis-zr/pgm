"""The prospective BN_13 intervention is separate from primary scoring."""
import copy
import json
from pathlib import Path
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'benchmarks/external'))
import run_boundary4 as boundary


def test_boundary_schedule_and_contract_are_fixed_eight_cells():
    plan = json.loads(boundary.PLAN.read_text())
    cells = boundary.scheduled_cells(plan)
    assert len(cells) == 8 and {cell['task'] for cell in cells} == {'BN_13'}
    assert plan['contract']['outer_seconds'] == 20 and plan['contract']['pgm_seconds'] == 9.5
    assert plan['budget']['diagnostic_ceiling_seconds'] == 8 * 20
    assert plan['candidate_commit'] == '33d2d8cb61036c132695b00fdbf14ca5cbfd9270'
    for policy in plan['policies']:
        arms = {'BASE_' + policy.upper(), 'PGM_' + policy.upper()}
        first = [cell['arm'] for cell in cells if cell['arm'] in arms and cell['replicate'] == 1]
        second = [cell['arm'] for cell in cells if cell['arm'] in arms and cell['replicate'] == 2]
        assert first == list(reversed(second))
    import pytest
    changed = copy.deepcopy(plan); changed['replicates'] = [3, 4]
    with pytest.raises(ValueError): boundary.scheduled_cells(changed)


def test_only_cli_budget_changes_in_every_inherited_arm_command(tmp_path):
    plan = json.loads(boundary.PLAN.read_text())
    original = ['python', '-m', 'pgm', '--input', 'model', '--budget', '19.5', '--memory-mib', '3072',
                '--seed', '1', '--epsilon', '1/200', '--delta', '1/1000000', '--policy', 'accepted']
    runner = SimpleNamespace(command=lambda *args: list(original))
    config = dict(diagnostic_plan=plan, pgm_allowance_s=9.5)
    for arm in plan['arms']:
        actual = boundary.diagnostic_command(runner, config, {}, arm, 1, tmp_path)
        expected = list(original); expected[expected.index('--budget') + 1] = '9.5'
        assert actual == expected
    assert original[original.index('--budget') + 1] == '19.5'
