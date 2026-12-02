"""A checked positivity specialization preserves the frozen arithmetic tape."""
import ctypes as C
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from pgm.algorithms.structural import cex_executor as E
from test_dense_cursor_kernel import configure, raw


@pytest.fixture(scope='module')
def positive_kernels(tmp_path_factory):
    compiler = os.environ.get('CXX') or shutil.which('clang++')
    if not compiler:
        pytest.skip('strict-FP clang++ compiler required')
    folder = tmp_path_factory.mktemp('positive_execution18')
    root = Path(__file__).resolve().parents[1]
    old = subprocess.check_output(['git', 'show',
        'c7fdb1b:src/pgm/algorithms/structural/cex_kernel.cpp'], cwd=root)
    assert hashlib.sha256(old).hexdigest() == '8c406966957e013006bd14e0cea33b7c1c225943d59aab7696d0e5cbb4fdcbd4'
    source = folder / 'old.cpp'; source.write_bytes(old)
    wrapper = folder / 'new.cpp'
    wrapper.write_text('#define CEX_POSITIVE_TEST 1\n#include ' + json.dumps(str(E.SRC)) + r'''
extern "C" uint64_t positive_count() { return test_positive_buckets; }
''')
    libraries = []
    for source in (source, wrapper):
        binary = source.with_suffix('.so')
        subprocess.run([compiler, *E.FLAGS, str(source), '-o', str(binary)],
                       check=True, capture_output=True, timeout=60)
        libraries.append(configure(binary))
    libraries[1].positive_count.restype = C.c_uint64
    return libraries


@pytest.mark.parametrize('kind', ['positive', 'one_zero', 'negative_zero',
                                 'message_becomes_positive', 'underflow'])
@pytest.mark.parametrize('queries', [None, (1,), ()])
def test_positivity_specialization_matches_frozen_tape(positive_kernels, kind, queries):
    model = dict(cards=[2, 3], evidence={}, factors=[
        dict(scope=(0, 1), values=[F(i + 2, 8) for i in range(6)]),
        dict(scope=(0,), values=[F(3, 4), F(5, 4)]),
        dict(scope=(1,), values=[F(1, 2), F(1), F(3, 2)])])
    if kind in ('one_zero', 'negative_zero', 'message_becomes_positive'):
        model['factors'][0]['values'][0] = F(0)
    if kind == 'underflow':
        model['factors'] = [dict(scope=(0,), values=[F(1), F(1, 2**power)])
                            for power in (500, 600)]
    words, values, _ = E.lower(model, [0, 1], query_variables=queries)
    if kind == 'negative_zero':
        values = [-0.0 if x == 0.0 else x for x in values]
    before = positive_kernels[1].positive_count()
    old, new = [raw(lib, words, values, model['cards']) for lib in positive_kernels]
    assert old == new
    if kind == 'underflow':
        assert new['rc'] == 3  # A positive product rounded to zero is RANGE.
    else:
        assert new['rc'] == 0
    # Even a source with a zero can produce a strictly positive summed
    # message. That property is established from the realized output table.
    assert positive_kernels[1].positive_count() > before
