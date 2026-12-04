"""D1 must enter PAC and publish; refusal or empty work cannot pass parity."""
import pytest
from research.campaigns.hp import check_dgp as C


@pytest.mark.parametrize('output', [
    dict(outcome='DEADLINE', K=48, mechanism={}, deadline_phase='injected construction'),
    dict(outcome='NUMERIC_RANGE_REFUSED', K=48, mechanism={}, refusal='injected refusal'),
    dict(outcome='COMPLETE', K=48, mechanism=dict(route='pac', published=48, Kq=48,
         batch_used=1024, draws=0)),
    dict(outcome='COMPLETE', K=48, mechanism=dict(route='pac', published=0, Kq=48,
         batch_used=1024, draws=2048)),
])
def test_d1_rejects_unexercised_or_unpublished_stream(monkeypatch, output):
    monkeypatch.setattr(C, 'load', lambda name: ({}, {}))
    monkeypatch.setattr(C.IG, 'solve', lambda *args, **kwargs: output)
    def forbidden(*args, **kwargs):
        pytest.fail('a refused or vacuous production stream was sent to replay')
    monkeypatch.setattr(C, 'run_stream', forbidden)
    with pytest.raises(AssertionError, match=output['outcome']):
        C.D1_forced_pac_matches_accepted()
