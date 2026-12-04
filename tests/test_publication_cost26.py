"""Exact publication work bounds, with the independent safety gates intact."""
from fractions import Fraction as F

import pytest

from pgm.validation import publication as p


def row(state, point, **changes):
    return dict(variable=0, var=0, state=state, lo=point, hi=point,
                point=point, guarantee='EXACT', **changes)


def raw(*rows):
    return dict(answers=list(rows), positive_mass_witness=True, outcome='PARTIAL')


def count_parses(monkeypatch):
    calls=[]
    def parse(value=0, *args):
        if isinstance(value, str): calls.append(value)
        return F(value, *args)
    monkeypatch.setattr(p, 'F', parse)
    return calls


def test_full_source_checks_parse_each_numeric_field_once(monkeypatch):
    calls=count_parses(monkeypatch)
    result=p.normalize_result(raw(row(0,'1/3'),row(1,'2/3')),[(0,0),(0,1)],{},F(1,200),
                              publication_inventory=((0,0),))
    assert len(calls)==6  # includes the unrequested state's three fields
    assert result['published']==1 and result['publication_projection']['validated_published']==2


@pytest.mark.parametrize('bad', ['malformed','infeasible','no_mass'])
def test_projection_cannot_hide_source_defect(bad):
    r=raw(row(0,'1/3'),row(1,'2/3'))
    if bad=='malformed': r['answers'][1]['hi']='oops'
    elif bad=='infeasible': r['answers'][1]=row(1,'1/3')
    else: r['positive_mass_witness']=None
    with pytest.raises(p.AdapterRefused):
        p.normalize_result(r,[(0,0),(0,1)],{},F(1,200),publication_inventory=((0,0),))


def test_wide_withheld_and_absent_states_keep_unknown_mass():
    wide=row(1,'1/2');wide.update(lo='0',hi='1',guarantee='DETERMINISTIC')
    for r in (raw(row(0,'1/3'),wide),raw(row(0,'1/3'))):
        checked=p.normalize_result(r,[(0,0),(0,1)],{},F(1,200))
        assert checked['published']==1 and checked['answers'][1]['guarantee']=='NOT_PUBLISHED'


def test_first_merge_has_no_comparison_but_independent_acceptance_remains(monkeypatch):
    calls=count_parses(monkeypatch);r=p.accepted_row(row(0,'1/3'),'auto',F(1,200))
    assert len(calls)==3
    selected={};p.merge_row(selected,(0,0),r)
    assert len(calls)==3 and selected[0,0]==r
    with pytest.raises(ValueError,match='invalid published'):
        p.accepted_row(row(0,'2'),'auto',F(1,200))
    with pytest.raises(ValueError,match='conflicting'):
        p.merge_row(selected,(0,0),row(0,'1/2'))
    assert selected[0,0]==r


def test_overlap_still_chooses_stronger_and_combined_box_is_checked():
    r=row(0,'1/3');r.update(lo='33/100',hi='34/100',guarantee='DETERMINISTIC')
    selected={(0,0):r};p.merge_row(selected,(0,0),row(0,'1/3'))
    assert selected[0,0]['guarantee']=='EXACT'
    selected[0,1]=row(1,'1/3')
    rows,outcome,guarantee,published,error=p.assemble([(0,0),(0,1)],selected,[2],True,'COMPLETE')
    assert outcome=='CERTIFICATE_DEFECT' and published==0 and error and not selected


def test_radius_recomputed_from_current_rows_with_three_parses(monkeypatch):
    calls=count_parses(monkeypatch);r=row(0,'1/2');r.update(lo='49/100',hi='51/100',guarantee='DETERMINISTIC')
    rows=[r,dict(guarantee='NOT_PUBLISHED')]
    assert p.max_published_radius(rows)==.01 and len(calls)==3
    r['hi']='52/100'
    assert p.max_published_radius(rows)==.02 and len(calls)==6
    assert p.max_published_radius([]) is None
