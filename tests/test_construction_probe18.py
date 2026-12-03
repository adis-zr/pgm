"""Construction forecasts pay for a probe with the plan's array footprint."""
from math import inf

import pytest

from pgm.algorithms.block import integrated as I


@pytest.mark.parametrize('largest', [1 << 20, 4 << 20, 16 << 20])
def test_probe_tracks_admitted_product_volume(monkeypatch, largest):
    monkeypatch.setattr(I, 'tnow', lambda: 0.)
    calls=[]
    def probe(deadline, *, entries):
        calls.append((deadline, entries))
        return dict(seconds_per_entry=0., seconds_per_group=0., probe_entries=entries)
    monkeypatch.setattr(I, '_measure_elimination_rate', probe)
    cap, plan, tried=I.memory_plan([(0,1), (0,1)], [4,largest//4], largest, 16<<20, 10., 5.)
    assert cap == largest and plan is not None
    assert calls == [(10.,largest)]
    rate=tried[0]['calibration']
    assert rate['probe_covers_largest_product'] is True
    assert rate['admitted_probe_bytes'] == 32*largest
    assert rate['admitted_probe_bytes'] + (16<<20) <= I.USABLE_BYTES


def test_probe_workspace_is_admitted_separately_from_execution(monkeypatch):
    monkeypatch.setattr(I, 'tnow', lambda: 0.)
    monkeypatch.setattr(I, 'USABLE_BYTES', 100<<20)
    monkeypatch.setattr(I, 'RECOVERY_BYTE_BUDGET', 0)
    monkeypatch.setattr(I, 'BATCH_BUDGET', 0)
    calls=[]
    def probe(deadline, *, entries):
        calls.append(entries)
        return dict(seconds_per_entry=0., seconds_per_group=0., probe_entries=entries)
    monkeypatch.setattr(I, '_measure_elimination_rate', probe)
    cap,plan,tried=I.memory_plan([(0,1), (0,1)], [4,1<<20], 4<<20, 16<<20, 10., 5.)
    assert plan is not None and calls
    assert calls[0]*32 <= (100-16)<<20
    assert tried[0]['calibration']['probe_covers_largest_product'] is False


@pytest.mark.parametrize('entries', [0, 1024, 2049, True])
def test_invalid_probe_sizes_are_refused_before_allocation(entries):
    with pytest.raises(ValueError): I._measure_elimination_rate(inf, entries=entries)


def test_real_probe_records_both_paid_observations():
    rate=I._measure_elimination_rate(inf, entries=4096)
    assert rate['probe_entries'] == 4096
    assert [n for n,_ in rate['observations']] == [6912,27648]
    assert all(seconds >= 0 for _,seconds in rate['observations'])
