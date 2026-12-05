from fractions import Fraction as F
import json
import os
from pathlib import Path
import subprocess
import pytest
from benchmarks.work.external.run import read_answers, compare, audit_meter
from benchmarks.work.external.ir import read_ledger
from benchmarks.work.external.audit import path_mapper


def test_query_parser_rejects_reordering_and_missing_rows(tmp_path):
    p=tmp_path/'answers'
    p.write_text('QUERY\n2\n3 0 .2\n3 1 .8\n')
    assert read_answers(p,[(3,0),(3,1)]) == {(3,0):F(1,5),(3,1):F(4,5)}
    with pytest.raises(ValueError): read_answers(p,[(3,1),(3,0)])
    p.write_text('QUERY\n2\n3 0 .2\n')
    with pytest.raises(ValueError): read_answers(p,[(3,0),(3,1)])


def test_accuracy_brackets_do_not_turn_uncertainty_into_success():
    ref=dict(outcome='COMPLETE',answers=[dict(variable=0,state=0,lo='2/5',hi='3/5',guarantee='DETERMINISTIC')])
    task=dict(epsilon='1/20',mode='auto')
    assert compare({(0,0):F(1,2)},ref,task)['numerical_status']=='UNRESOLVED'
    assert compare({(0,0):F(1,5)},ref,task)['numerical_status']=='OUTSIDE'
    task['epsilon']='1/5'
    assert compare({(0,0):F(1,2)},ref,task)['numerical_status']=='WITHIN'
    task['mode']='exact'
    assert compare({(0,0):F(1,2)},ref,task)['numerical_status']=='UNRESOLVED'
    ref['answers'][0]['guarantee']='PAC'
    with pytest.raises(ValueError): compare({(0,0):F(1,2)},ref,task)


def test_archive_relocation_preserves_prefix_boundaries():
    resolve=path_mapper(['/original=/restored','/original/deeper=/specific'])
    assert resolve('/original/deeper/input.uai')==Path('/specific/input.uai')
    assert resolve('/original/input.uai')==Path('/restored/input.uai')
    assert resolve('/original-sibling/input.uai')==Path('/original-sibling/input.uai')
    with pytest.raises(ValueError):path_mapper(['relative=/absolute'])


@pytest.mark.parametrize('rational',['1/3','1/10','9007199254740993/18014398509481984','9007199254740995/18014398509481984'])
def test_rational_adapter_rounding_query_subset_and_meter_parity(tmp_path,rational):
    build=os.environ.get('PGM_EXTERNAL_IR_BUILD')
    if not build: pytest.skip('optional libDAI LLVM build required')
    build=Path(build); cat=json.loads((build/'CATALOG.json').read_text())
    q=F(rational)
    model=tmp_path/'model.uai'
    model.write_text(f'MARKOV\n2\n2 2\n2\n1 0\n1 1\n2\n{1-q} {q}\n2\n2 3\n')
    ev=tmp_path/'evid'; ev.write_text('0\n')
    query=tmp_path/'query'; query.write_text('1\n0 1\n')
    outputs=[]
    for name in ('plain','counted'):
        out=tmp_path/name; out.mkdir(); work=out/'work'; work.mkdir()
        p=subprocess.run([str(build/('libdai_'+name)),str(model),str(ev),str(out/'answer'),str(out/'side'),
              'JTREE[inference=SUMPROD,updates=HUGIN]',str(query)],env={**os.environ,'PGM_IR_LEDGER_DIR':str(work)},capture_output=True)
        assert p.returncode==0,p.stderr
        got=read_answers(out/'answer',[(0,1)])
        assert abs(float(got[0,1])-float(q))<=2**-52
        outputs.append((out/'answer').read_bytes())
        d=read_ledger(next(work.glob('*.irbin')),cat)
        assert d['terminal'] and not d['overflow']
        if name=='counted':
            assert d['totals']['ir_instructions']>0 and d['phases']['parse']['opaque_calls']>0
            receipt=dict(outcome='COMPLETED',pid=d['pid'],group_empty_at_receipt=True,cleanup_unresolved=False,nested_groups_live_at_receipt=0)
            assert audit_meter(out,cat,receipt)['accounting_complete']
            receipt['pid']+=1
            assert not audit_meter(out,cat,receipt)['accounting_complete']
    assert outputs[0]==outputs[1]
