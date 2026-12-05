from copy import deepcopy

import pytest

from research.campaigns.hp.checkpoint_control import deadline_preserved_checkpoint


def record(interrupted):
    d = dict(checkpoints_completed=2, checkpoints_declared=4,
             checkpoint_plan=dict(plan=[100, 200, 400, 800]),
             checkpoints=[dict(index=1, N=100, completed=True),
                          dict(index=2, N=200, completed=True)],
             certificate=dict(N=200),
             sampling_stop='work allowance reached before checkpoint 3')
    if interrupted:
        d.update(checkpoint_interrupted=dict(index=3, steps_done=300, reason='DEADLINE'),
                 sampling_stop='work clock expired inside checkpoint 3')
    return d


@pytest.mark.parametrize('interrupted', [False, True])
def test_both_deadline_positions_preserve_the_last_certificate(interrupted):
    assert deadline_preserved_checkpoint(record(interrupted))


@pytest.mark.parametrize('field,value', [('certificate', {'N': 300}),
    ('sampling_stop', 'plan exhausted'), ('checkpoints_completed', 3),
    ('checkpoint_interrupted', {'index': 3, 'steps_done': 199, 'reason': 'DEADLINE'}),
    ('checkpoint_interrupted', {'index': 3, 'steps_done': 400, 'reason': 'DEADLINE'}),
    ('checkpoint_interrupted', {'index': 4, 'steps_done': 300, 'reason': 'DEADLINE'}),
    ('checkpoint_interrupted', {'index': 3, 'steps_done': 300, 'reason': ''})])
def test_unchecked_or_inconsistent_progress_is_rejected(field, value):
    d = deepcopy(record(True)); d[field] = value
    assert not deadline_preserved_checkpoint(d)
