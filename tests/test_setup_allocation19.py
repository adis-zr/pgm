from copy import deepcopy
import math

import pytest

from pgm.planning.setup import SetupAllocation
from pgm.runtime.envelope import StructuralAllocation
from test_query_adaptive14_allocation import _real_controller_pipeline


@pytest.mark.parametrize('ready', [100.,100.1,100.8,101.6,102.,103.])
def test_setup_is_paid_and_only_remaining_request_can_fund_compute(ready):
    p=SetupAllocation.create(100.,102.,.25)
    stage=p.begin_compute(ready)
    assert stage['paid_setup_s']==ready-100.
    assert stage['available_compute_s']==pytest.approx(max(0.,min(.5,101.7-ready)))
    assert stage['compute_deadline_monotonic']<=p.envelope.compute_deadline
    assert p.envelope.compute_deadline<=p.envelope.worker_return<=102.
    p.check_stage(stage, max(ready,102.))


@pytest.mark.parametrize('field', ['fraction','compute_seconds','schema'])
def test_changed_allocation_is_rejected(field):
    p=SetupAllocation.create(100.,102.,.25); packet=p.packet();packet[field]=0
    with pytest.raises(ValueError):
        SetupAllocation.from_packet(packet,envelope=p.envelope,now=100.1)


@pytest.mark.parametrize('value', [True,math.nan,math.inf,99.])
def test_bad_ready_time_is_not_a_new_budget(value):
    with pytest.raises(ValueError): SetupAllocation.create(100.,102.,.25).begin_compute(value)


def test_changed_or_future_stage_is_rejected():
    p=SetupAllocation.create(100.,102.,.25); stage=p.begin_compute(100.2)
    with pytest.raises(ValueError): p.check_stage(stage,100.1)
    bad=deepcopy(stage);bad['compute_deadline_monotonic']+=.1
    with pytest.raises(ValueError): p.check_stage(bad,101.)


def test_paid_launch_delay_preserves_selected_compute_with_actual_exact_worker(tmp_path,monkeypatch):
    result,prices,commands,windows,staged,calls=_real_controller_pipeline(
        tmp_path,monkeypatch,fraction=.25,setup=.4,proof_at=.7)
    # Same 2-second request, same quarter-share, real exact arithmetic.
    # Previously setup consumed almost the entire .4625-second compute slice.
    old=StructuralAllocation.create(0.,1.85,.25)
    assert old.envelope.compute_deadline<.7
    assert result['published']==2 and result['hard_deadline_respected']
    stage=result['attempts'][0]['compute_stage']
    assert stage['paid_setup_s']==.4
    assert stage['available_compute_s']==pytest.approx(prices[0])
    assert calls[0][1]==pytest.approx(.4+prices[0])
    assert calls[0][1]<windows[0].compute_deadline
