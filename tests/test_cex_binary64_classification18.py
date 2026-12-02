"""Check the native range gate over every IEEE exponent and sign class.

This is independent of inference fixtures: finite normals must agree with
Python's floating comparison/classification, including boundary mantissas,
subnormals, signed zeros, infinities, and NaN payloads.
"""
import ctypes
import json
import math
import os
from pathlib import Path
import random
import shutil
import struct
import subprocess
import sys

import pytest

from pgm.algorithms.structural.cex_executor import FLAGS, SRC


def test_positive_normal_matches_ieee_classes(tmp_path):
    compiler = os.environ.get('CXX') or shutil.which('clang++')
    if not compiler:
        pytest.skip('strict-FP clang++ compiler required')
    wrapper = tmp_path / 'classification.cpp'
    wrapper.write_text('#include ' + json.dumps(str(Path(SRC).resolve())) + r'''
extern "C" int classify_bits(uint64_t bits) {
    double value; std::memcpy(&value, &bits, sizeof value);
    return positive_normal(value);
}
''')
    binary = tmp_path / 'classification.so'
    subprocess.run([compiler, *FLAGS, str(wrapper), '-o', str(binary)],
                   check=True, capture_output=True, timeout=60)
    lib = ctypes.CDLL(str(binary))
    lib.classify_bits.argtypes = [ctypes.c_uint64]
    lib.classify_bits.restype = ctypes.c_int
    rng = random.Random(18001)
    mantissas = (0, 1, (1 << 51) - 1, 1 << 51, (1 << 52) - 2, (1 << 52) - 1)
    words = [(sign << 63) | (exponent << 52) | mantissa
             for sign in (0, 1) for exponent in range(2048)
             for mantissa in mantissas]
    words += [rng.getrandbits(64) for _ in range(10000)]
    for bits in words:
        value = struct.unpack('=d', struct.pack('=Q', bits))[0]
        expected = math.isfinite(value) and value >= sys.float_info.min
        assert bool(lib.classify_bits(bits)) == expected, hex(bits)
