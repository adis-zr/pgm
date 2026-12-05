"""Independent controls for the optional native observer, not solver certificates."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import struct
import sys
import pytest
from benchmarks.work.external import ir


@pytest.fixture
def compiler():
    cxx = os.environ.get('CXX', 'clang++')
    if not shutil.which(cxx):
        pytest.skip('LLVM observer needs Clang')
    version = subprocess.check_output([cxx,'--version'],text=True)
    if sys.platform!='linux' or 'clang version 21.1.5' not in version:
        pytest.skip('optional LLVM observer is qualified with Clang 21.1.5 on Linux')
    return cxx


def execute(tmp_path, compiler, text, *, instrument=True):
    cat = ir.catalog([text])
    generated, segments = ir.transform(text, cat)
    path = tmp_path/'fixture.ll'; path.write_text(generated if instrument else text)
    binary = tmp_path/'fixture'
    counter = Path(ir.__file__).with_name('counter.cpp')
    obj = tmp_path/'counter.o'
    subprocess.run([compiler, '-O2', '-std=c++11', '-c', str(counter),
                    f'-DPGM_IR_COLUMNS={len(cat["columns"])}', f'-DPGM_IR_BYTE_COLUMN={cat["columns"].index("bulk_memory_bytes")}', '-o', str(obj)], check=True)
    subprocess.run([compiler, '-O0', str(path), str(obj), '-o', str(binary)], check=True)
    work = tmp_path/'work'; work.mkdir()
    p = subprocess.run([str(binary)], env={**os.environ, 'PGM_IR_LEDGER_DIR':str(work)}, capture_output=True)
    files = list(work.glob('*.irbin')); assert len(files) == 1
    return p, ir.read_ledger(files[0], cat), segments, cat


LOOP = '''
target triple = "x86_64-unknown-linux-gnu"
@answer = global double 0.0
declare void @__pgm_ir_phase(i32)
define i32 @main() {
entry:
  call void @__pgm_ir_phase(i32 5)
  br label %head
head:
  %i = phi i64 [ 0, %entry ], [ %next, %join ]
  %a = phi double [ 0.0, %entry ], [ %val, %join ]
  %keep = icmp slt i64 %i, 10
  br i1 %keep, label %body, label %end
body:
  %b = fadd double %a, 1.0
  %bit = and i64 %i, 1
  %is_even = icmp eq i64 %bit, 0
  br i1 %is_even, label %even, label %odd
even:
  %c = fmul double %b, 2.0
  br label %join
odd:
  br label %join
join:
  %val = phi double [ %c, %even ], [ %b, %odd ]
  %next = add i64 %i, 1
  br label %head
end:
  store volatile double %a, ptr @answer
  ret i32 0
}
'''


def test_known_loop_branches_and_phi_counts(tmp_path, compiler):
    p, d, _, _ = execute(tmp_path, compiler, LOOP)
    assert p.returncode == 0 and d['terminal'] and not d['overflow']
    t = d['totals']
    assert (t['ir_instructions'], t['fp_add'], t['fp_mul'], t['ir_phi']) == (132, 10, 5, 32)
    assert d['phases']['inference']['ir_instructions'] == 132


def test_noreturn_does_not_charge_unexecuted_suffix(tmp_path, compiler):
    text = '''
declare void @exit(i32) noreturn
define i32 @main() {
  call void @exit(i32 0)
  %x = fadd double 1.0, 2.0
  ret i32 0
}
'''
    p, d, _, _ = execute(tmp_path, compiler, text)
    assert p.returncode == 0 and d['terminal']
    assert d['totals']['ir_instructions'] == 1 and d['totals']['fp_add'] == 0
    assert d['totals']['external:@exit'] == 1


def test_dynamic_bulk_volume_and_nested_gep(tmp_path, compiler):
    text = '''
@src = global [80 x i8] zeroinitializer
@dst = global [80 x i8] zeroinitializer
declare void @llvm.memcpy.p0.p0.i64(ptr, ptr, i64, i1)
define i32 @main() {
  %n = add i64 32, 32
  call void @llvm.memcpy.p0.p0.i64(ptr getelementptr (i8, ptr @dst, i64 4), ptr @src, i64 %n, i1 false)
  ret i32 0
}
'''
    p, d, _, _ = execute(tmp_path, compiler, text)
    assert p.returncode == 0
    assert d['totals']['bulk_memory_bytes'] == 64 and d['totals']['ir_instructions'] == 3


def test_no_terminal_is_spent_work_only(tmp_path, compiler):
    text = '''
declare void @_exit(i32) noreturn
define i32 @main() {
  call void @_exit(i32 0)
  unreachable
}
'''
    p, d, _, _ = execute(tmp_path, compiler, text)
    assert p.returncode == 0 and not d['terminal']
    assert d['totals']['ir_instructions'] == 1


def test_exception_segments_and_numeric_parity(tmp_path, compiler):
    src = tmp_path/'throw.cpp'
    src.write_text('''
#include <cstdio>
volatile double a=1.25, b=2.5, c;
__attribute__((noinline)) void f() { c=a+b; throw 7; c=a*b; }
int main() { try { f(); } catch(int) { c=a-b; } printf("%.17g\\n",c); }
''')
    ll = tmp_path/'throw.ll'
    subprocess.run([compiler, '-O2', '-ffp-contract=off', '-S', '-emit-llvm', str(src), '-o', str(ll)], check=True)
    p, d, _, _ = execute(tmp_path, compiler, ll.read_text())
    assert p.returncode == 0 and p.stdout.strip() == b'-1.25'
    assert d['terminal'] and d['totals']['fp_add'] == 1 and d['totals']['fp_sub'] == 1 and d['totals']['fp_mul'] == 0
    plain = tmp_path/'plain'; plain.mkdir()
    q, e, _, _ = execute(plain, compiler, ll.read_text(), instrument=False)
    assert q.stdout == p.stdout and e['totals']['ir_instructions'] == 0


def test_unknown_ir_fails_closed():
    with pytest.raises(ValueError, match='unrecognized'):
        ir.transform('define i32 @main() {\n  %a = invented i32 1\n  ret i32 0\n}\n', ir.catalog([]))


def test_vector_lanes_are_not_vector_instruction_count():
    cat = ir.catalog([])
    w = ir.weights('fmul', '%v = fmul <4 x double> %a, %b', cat)
    assert w['fp_mul'] == 4 and w['ir_instructions'] == 1


def test_interrupted_counter_transaction_cannot_claim_complete(tmp_path):
    cat=ir.catalog([]);cols=len(cat['columns'])
    values=[0x50474d4952574f52,1,123,0,0,cols,10,5]+[0]*(cols*10)
    values[8+5*cols+cat['columns'].index('ir_instructions')]=7
    path=tmp_path/'partial.irbin';path.write_bytes(struct.pack('<'+'Q'*len(values),*values))
    d=ir.read_ledger(path,cat)
    assert not d['terminal'] and d['inconsistent_subtotals']
    values[3]=1;path.write_bytes(struct.pack('<'+'Q'*len(values),*values))
    with pytest.raises(ValueError,match='subtotal'):ir.read_ledger(path,cat)
    assert ir.read_ledger(path,cat,allow_partial=True)['inconsistent_subtotals']
