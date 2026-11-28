from pathlib import Path
import importlib.util
import json
import pytest
from pgm.algorithms.block import integrated

spec=importlib.util.spec_from_file_location('reserve_probe',Path(__file__).with_name('reserve_observer.py'))
probe=importlib.util.module_from_spec(spec);spec.loader.exec_module(probe)

def test_only_engine_budget_changes_and_record_keeps_construction_shift(tmp_path,monkeypatch):
    calls=[]
    def original(*a,**kw):calls.append((a,kw));return {'sentinel':True}
    monkeypatch.setattr(integrated,'solve',original)
    assert probe.install(tmp_path,.25) is original
    assert integrated.solve('fixture',19.,seed=2,eps='1/200',delta='1/2000000')=={'sentinel':True}
    assert calls==[(('fixture',18.75),dict(seed=2,eps='1/200',delta='1/2000000'))]
    assert json.loads((tmp_path/'RESERVE.json').read_text())['construction_cutoff_advance_s']==.125

def test_no_parameter_search_or_unadmitted_short_request(tmp_path,monkeypatch):
    original=integrated.solve;monkeypatch.setattr(integrated,'solve',original)
    with pytest.raises(ValueError):probe.install(tmp_path,.2)
    probe.install(tmp_path,.25)
    with pytest.raises(ValueError):integrated.solve('fixture',.2)
