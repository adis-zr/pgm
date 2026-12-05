"""Executed, post-optimization LLVM IR work (not retired CPU instructions).

This deliberately small instrumenter accepts Clang's Linux textual IR, rejects
unknown instructions, and lets Clang verify the transformed module. Accounting
segments end before each call/terminator, so an exception cannot charge the
unexecuted suffix of a block. PHIs and landingpads stay in their required places.
The measurement hooks and their implementation never count themselves.
"""
from collections import Counter
import json
from pathlib import Path
import re

PHASES = ('bootstrap', 'parse', 'clamp_build', 'construct', 'init', 'inference',
          'recovery', 'publication', 'diagnostics', 'cleanup')
OPS = set('ret br switch indirectbr invoke callbr resume catchswitch catchret cleanupret unreachable '
          'fneg add fadd sub fsub mul fmul udiv sdiv fdiv urem srem frem shl lshr ashr and or xor '
          'extractelement insertelement shufflevector extractvalue insertvalue alloca load store '
          'fence cmpxchg atomicrmw getelementptr trunc zext sext fptrunc fpext fptoui fptosi uitofp sitofp '
          'ptrtoint inttoptr bitcast addrspacecast icmp fcmp phi select freeze call va_arg landingpad '
          'catchpad cleanuppad'.split())
TERM = set('ret br switch indirectbr invoke callbr resume catchswitch catchret cleanupret unreachable'.split())
BASE = ['ir_instructions'] + ['ir_' + x for x in sorted(OPS)] + [
    'fp_add', 'fp_sub', 'fp_mul', 'fp_div', 'fp_rem', 'fp_neg', 'fp_compare',
    'math_calls', 'opaque_calls', 'indirect_calls', 'bulk_memory_bytes']
LABEL = re.compile(r'^(?:[-\w.$]+|"[^"]+"):\s*(?:;.*)?$')
ASSIGN = re.compile(r'^%(?:[-\w.$]+|"[^"]+")\s*=\s*')
SYMBOL = r'@(?:[-\w.$]+|"[^"]+")'


def instruction(line):
    s = ASSIGN.sub('', line.strip())
    s = re.sub(r'^(?:tail|notail)\s+', '', s)
    if s.startswith('musttail '):
        raise ValueError('musttail needs a dedicated adjacency rule')
    op = s.split(None, 1)[0] if s else ''
    return op if op in OPS else None


def symbols(text):
    return set(re.findall(r'^define\b[^\n]*?(' + SYMBOL + r')\(', text, re.M))


def external_symbols(text, defined):
    return set(re.findall(r'^declare\b[^\n]*?(' + SYMBOL + r')\(', text, re.M)) - defined


def catalog(texts):
    defined = set().union(*(symbols(t) for t in texts))
    external = set().union(*(external_symbols(t, defined) for t in texts))
    external = sorted(s for s in external if not s.startswith('@llvm.') and not s.startswith('@__pgm_ir_'))
    return dict(schema='pgm.llvm-work/1', phases=list(PHASES), columns=BASE + ['external:' + s for s in external],
                defined=sorted(defined), external=external)


def weights(op, body, cat):
    # Measurement-only phase markers are excluded from the measured program.
    if re.search(r'@__pgm_ir_', body):
        return Counter()
    w = Counter(ir_instructions=1)
    w['ir_' + op] = 1
    lanes = re.search(r'<(\d+) x (?:double|float|half|i\d+)>', body)
    if '<vscale x ' in body:
        raise ValueError('scalable vector accounting is not qualified')
    n = int(lanes[1]) if lanes else 1
    key = dict(fadd='fp_add', fsub='fp_sub', fmul='fp_mul', fdiv='fp_div',
               frem='fp_rem', fneg='fp_neg', fcmp='fp_compare').get(op)
    if key:
        w[key] = n
    if op in ('call', 'invoke', 'callbr'):
        m = re.search(r'(' + SYMBOL + r')\(', body)
        if m:
            name = m[1]
            if name in cat['external']:
                w['opaque_calls'] = 1
                w['external:' + name] = 1
            if re.match(r'@(?:llvm\.)?(?:log|exp|pow|sqrt|fabs|sin|cos|fma)(?:[.(]|$)', name):
                w['math_calls'] = n
            if name.startswith(('@llvm.fma.', '@llvm.fmuladd.')):
                w['fp_add'] = n
                w['fp_mul'] = n
        elif re.search(r'\basm\b', body):
            w['opaque_calls'] = 1
        else:
            w['indirect_calls'] = 1
    return w


def transform(text, cat):
    columns = {k: i for i, k in enumerate(cat['columns'])}
    out, constants, manifests = [], [], []
    active = False
    pending = Counter()
    buf = []
    op = None

    def flush():
        nonlocal pending, buf, op
        if not buf:
            return
        body = '\n'.join(buf)
        w = weights(op, body, cat)
        pending.update(w)
        if op in TERM or op == 'call':
            if pending:
                ix = len(constants)
                pairs = sorted((columns[k], v) for k, v in pending.items() if v)
                init = ', '.join('{ i32, i32 } { i32 %d, i32 %d }' % p for p in pairs)
                constants.append(f'@__pgm_ir_w{ix} = private unnamed_addr constant [{len(pairs)} x {{ i32, i32 }}] [{init}], align 4')
                out.append(f'  call void @__pgm_ir_hit(ptr @__pgm_ir_w{ix}, i64 {len(pairs)})')
                manifests.append(dict(index=ix, weights=dict(pending)))
                pending = Counter()
            if '@llvm.memcpy.' in body or '@llvm.memmove.' in body or '@llvm.memset.' in body:
                # Clang emits the byte extent as the only i64 scalar argument.
                args = re.findall(r',\s*i64(?: noundef)? ([%][-\w.$]+|\d+),\s*i1\b', body)
                if len(args) != 1:
                    raise ValueError('unhandled memory intrinsic extent: ' + body)
                out.append(f'  call void @__pgm_ir_bytes(i64 {args[0]})')
        out.extend(buf)
        buf, op = [], None

    for line in text.splitlines():
        if line.startswith('define '):
            if active:
                raise ValueError('nested definition')
            active = True
            out.append(line)
        elif active:
            if line == '}':
                flush()
                if pending:
                    raise ValueError('unterminated accounting segment')
                out.append(line)
                active = False
            elif LABEL.match(line):
                flush()
                if pending:
                    raise ValueError('fallthrough IR block')
                out.append(line)
            else:
                found = instruction(line)
                if found:
                    flush()
                    op, buf = found, [line]
                elif not line.strip() or line.lstrip().startswith(';'):
                    if buf:
                        buf.append(line)
                    else:
                        out.append(line)
                elif op in ('switch', 'invoke', 'landingpad', 'catchswitch', 'callbr'):
                    buf.append(line)
                else:
                    raise ValueError('unrecognized IR: ' + line)
        else:
            out.append(line)
    if active:
        raise ValueError('unterminated function')
    # Existing declarations are used by the driver; duplicate declarations are invalid.
    for name, decl in [('@__pgm_ir_hit', 'declare void @__pgm_ir_hit(ptr, i64)'),
                       ('@__pgm_ir_bytes', 'declare void @__pgm_ir_bytes(i64)')]:
        if not re.search(r'^declare\b[^\n]*?' + re.escape(name) + r'\(', text, re.M):
            out.append(decl)
    out.extend(constants)
    transformed = '\n'.join(out) + '\n'
    # The observer adds writes/calls to formerly pure functions. Do not leave
    # stale optimizer promises on their definitions or call sites.
    transformed = re.sub(r'\bmemory\([^)]*\)', '', transformed)
    transformed = re.sub(r'\b(?:nofree|nosync|speculatable|willreturn|mustprogress|norecurse)\b', '', transformed)
    return transformed, manifests


def read_ledger(path, cat, *, allow_partial=False):
    import struct
    b = Path(path).read_bytes()
    if len(b) != (8 + len(cat['columns']) * len(cat['phases'])) * 8:
        raise ValueError('counter file size differs from catalog')
    a = struct.unpack('<' + 'Q' * (len(b) // 8), b)
    magic, version, pid, terminal, overflow, cols, phases, phase = a[:8]
    if (magic, version, cols, phases) != (0x50474d4952574f52, 1, len(cat['columns']), len(cat['phases'])):
        raise ValueError('counter identity mismatch')
    counts = {name: dict(zip(cat['columns'], a[8 + i * cols:8 + (i + 1) * cols]))
              for i, name in enumerate(cat['phases'])}
    inconsistent = []
    for name, row in counts.items():
        if row['ir_instructions'] != sum(row['ir_' + op] for op in OPS):
            inconsistent.append(name + ': instruction subtotal mismatch')
        if row['opaque_calls'] < sum(row.get('external:' + s, 0) for s in cat['external']):
            inconsistent.append(name + ': external call subtotal mismatch')
    if inconsistent and terminal and not allow_partial:
        raise ValueError('; '.join(inconsistent))
    totals = Counter()
    for row in counts.values():
        totals.update(row)
    return dict(pid=pid, terminal=bool(terminal), overflow=bool(overflow), last_phase=cat['phases'][phase],
                inconsistent_subtotals=inconsistent,
                phases=counts, totals=dict(totals))
