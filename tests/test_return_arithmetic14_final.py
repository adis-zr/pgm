"""Final source declarations cannot waive fixed-work arithmetic evidence."""
import ast
from collections import Counter
from copy import deepcopy
from pathlib import Path

import pytest

from benchmarks.external import return_arithmetic14_final as h


def frozen_config():
    baseline = {path: 'a' * 64 for path, rule in h.SOURCE_CHANGE_CONTRACT.items()
                if rule['operation'] == 'M'}
    baseline['src/pgm/algorithms/response/response_certificate.py'] = 'c' * 64
    baseline['src/pgm/policies/experimental.py'] = 'd' * 64
    candidate = dict(baseline)
    candidate.update({path: 'b' * 64 for path in h.SOURCE_CHANGE_CONTRACT})
    candidate.update(h.NARROW_SOURCE_BLOBS)
    config = dict(roots={
        'baseline': dict(source_manifest=baseline),
        'candidate': dict(source_manifest=candidate),
    })
    config['source_change_contract'] = deepcopy(h.SOURCE_CHANGE_CONTRACT)
    config['inference_source_review'] = h.inference_source_review(config)
    return config


def refreeze_review(config):
    config['inference_source_review'] = h.inference_source_review(config)
    return config['inference_source_review']


def test_all_declared_modifications_and_additions_are_bound_with_exact_operations():
    config = frozen_config()
    review = h.inference_source_review(config)
    assert review['status'] == 'DECLARED_CHANGES'
    assert len(review['differences']) == len(h.SOURCE_CHANGE_CONTRACT) == 39
    assert Counter(rule['operation'] for rule in h.SOURCE_CHANGE_CONTRACT.values()) == {'M': 33, 'A': 6}
    assert h.SOURCE_CHANGE_CONTRACT['src/pgm/algorithms/block/macro_adjoint.py']['operation'] == 'A'
    assert h.SOURCE_CHANGE_CONTRACT['src/pgm/algorithms/structural/stream_float.py']['operation'] == 'M'
    for path in ('src/pgm/algorithms/block/ancestral_response.py',
                 'src/pgm/algorithms/block/layered_contraction.py',
                 'src/pgm/algorithms/quotient/coarse_envelope.py',
                 'src/pgm/algorithms/quotient/pac_actions.py',
                 'src/pgm/algorithms/quotient/unified_pac_planner.py',
                 'src/pgm/backends/quotient.py',
                 'src/pgm/planning/decisions.py'):
        assert h.SOURCE_CHANGE_CONTRACT[path]['operation'] == 'M'
    assert review['unchanged_files'] == 2
    assert review['scope'] == ['src/pgm/', 'pyproject.toml']
    assert not h.source_review_faults(config)
    assert not any(review[key] for key in (
        'unexpected_changes', 'missing_declared_changes', 'wrong_operations', 'reviewed_blob_mismatches'))
    for row in review['differences']:
        rule = h.SOURCE_CHANGE_CONTRACT[row['path']]
        assert row['operation'] == rule['operation']
        assert row['reason'] == rule['reason']
        assert row['baseline_sha256'] == ('a' * 64 if rule['operation'] == 'M' else None)
        assert row['candidate_sha256'] == h.NARROW_SOURCE_BLOBS.get(row['path'], 'b' * 64)


def test_protected_scope_includes_package_version_and_every_package_source():
    assert h.protected('pyproject.toml')
    assert h.protected('src/pgm/algorithms/new_package/new_source.py')
    assert h.protected('src/pgm/algorithms/structural/cex_kernel.cpp')
    assert not h.protected('src/pgm_other/module.py')
    assert not h.protected('tests/test_new_source.py')
    assert not h.protected('documentation/notes.md')


@pytest.mark.parametrize('path', sorted(h.SOURCE_CHANGE_CONTRACT))
def test_every_declared_change_is_required_even_when_the_review_is_recomputed(path):
    config = frozen_config()
    if h.SOURCE_CHANGE_CONTRACT[path]['operation'] == 'A':
        del config['roots']['candidate']['source_manifest'][path]
    else:
        config['roots']['candidate']['source_manifest'][path] = 'a' * 64
    review = refreeze_review(config)
    assert path in review['missing_declared_changes']
    assert review['status'] == 'INVALID'
    assert h.source_review_faults(config)


@pytest.mark.parametrize('operation', ['A', 'M', 'D'])
def test_unexpected_protected_source_addition_modification_or_deletion_is_rejected(operation):
    config = frozen_config()
    path = ('src/pgm/new_unreviewed_module.py' if operation == 'A'
            else 'src/pgm/algorithms/response/response_certificate.py')
    candidate = config['roots']['candidate']['source_manifest']
    if operation == 'D':
        del candidate[path]
    else:
        candidate[path] = 'e' * 64
    review = refreeze_review(config)
    assert review['unexpected_changes'] == [path]
    assert next(row for row in review['differences'] if row['path'] == path)['operation'] == operation
    assert h.source_review_faults(config)


@pytest.mark.parametrize('declared,actual', [('A', 'M'), ('M', 'A'), ('M', 'D')])
def test_declared_path_does_not_authorize_the_wrong_filesystem_operation(declared, actual):
    config = frozen_config()
    path = next(path for path, rule in h.SOURCE_CHANGE_CONTRACT.items() if rule['operation'] == declared)
    if actual == 'M':
        config['roots']['baseline']['source_manifest'][path] = 'a' * 64
    elif actual == 'A':
        del config['roots']['baseline']['source_manifest'][path]
    else:
        del config['roots']['candidate']['source_manifest'][path]
    review = refreeze_review(config)
    assert path in review['wrong_operations']
    assert h.source_review_faults(config)


def test_reviewed_narrow_blobs_cannot_change_under_an_unchanged_declaration():
    assert len(h.NARROW_SOURCE_BLOBS) == 31
    assert set(h.NARROW_SOURCE_BLOBS) == {
        'src/pgm/algorithms/block/integrated.py',
        'src/pgm/algorithms/block/ancestral_response.py',
        'src/pgm/algorithms/block/layered_contraction.py',
        'src/pgm/algorithms/block/macro_adjoint.py',
        'src/pgm/algorithms/block/recovery_plan.py',
        'src/pgm/algorithms/block/recovery_work.py',
        'src/pgm/algorithms/block/support_closure.py',
        'src/pgm/algorithms/quotient/coarse_envelope.py',
        'src/pgm/algorithms/quotient/pac_actions.py',
        'src/pgm/algorithms/quotient/unified_pac_planner.py',
        'src/pgm/algorithms/response/spectral_interaction_exact.py',
        'src/pgm/algorithms/response/spectral_witness.py',
        'src/pgm/algorithms/response/spectral_heatbath_run.py',
        'src/pgm/algorithms/structural/cex_executor.py',
        'src/pgm/algorithms/structural/cex_kernel.cpp',
        'src/pgm/algorithms/structural/closure_scout.py',
        'src/pgm/algorithms/structural/conditional_bounds.py',
        'src/pgm/algorithms/structural/core.py',
        'src/pgm/algorithms/structural/stream_kernel.cpp',
        'src/pgm/algorithms/structural/stream_float.py',
        'src/pgm/backends/response.py',
        'src/pgm/backends/quotient.py',
        'src/pgm/backends/worker.py',
        'src/pgm/planning/decisions.py',
        'src/pgm/planning/features.py',
        'src/pgm/planning/stream_cost.py',
        'src/pgm/runtime/attempts.py',
        'src/pgm/runtime/completion.py',
        'src/pgm/runtime/supervise.py',
        'src/pgm/switchboard.py',
        'src/pgm/validation/publication.py',
    }
    for path in h.NARROW_SOURCE_BLOBS:
        config = frozen_config()
        config['roots']['candidate']['source_manifest'][path] = '0' * 64
        review = refreeze_review(config)
        assert review['reviewed_blob_mismatches']
        assert review['status'] == 'INVALID'
        assert h.source_review_faults(config)


def test_permitted_hash_change_after_freeze_still_invalidates_the_frozen_record():
    config = frozen_config()
    path = 'src/pgm/__init__.py'
    config['roots']['candidate']['source_manifest'][path] = 'f' * 64
    assert h.inference_source_review(config)['status'] == 'DECLARED_CHANGES'
    assert 'frozen inference source delta differs' in h.source_review_faults(config)


@pytest.mark.parametrize('tamper', ['reason', 'operation', 'omit', 'add', 'record'])
def test_frozen_contract_or_report_tampering_is_rejected(tamper):
    config = frozen_config()
    path = 'src/pgm/__init__.py'
    if tamper in ('reason', 'operation'):
        config['source_change_contract'][path][tamper] = 'tampered'
    elif tamper == 'omit':
        del config['source_change_contract'][path]
    elif tamper == 'add':
        config['source_change_contract']['src/pgm/unreviewed.py'] = dict(operation='A', reason='unreviewed')
    else:
        config['inference_source_review']['differences'].pop()
    faults = h.source_review_faults(config)
    assert ('frozen inference source delta differs' if tamper == 'record'
            else 'source change declaration differs') in faults


def test_version_parsing_reads_literal_metadata_without_executing_module_text():
    module = "raise RuntimeError('must not execute')\n__version__ = '0.3.9'\n"
    assert h.parse_versions(module, '[project]\nversion = "0.3.9"\n') == dict(module='0.3.9', project='0.3.9')


@pytest.mark.parametrize('module', ['', '__version__ = 9',
    "__version__='0.3.9'\n__version__='0.3.9'", '__version__ = str(9)'])
def test_missing_duplicate_or_nonliteral_module_version_is_rejected(module):
    with pytest.raises(ValueError):
        h.parse_versions(module, '[project]\nversion = "0.3.9"\n')


def test_nonstring_project_version_is_rejected():
    with pytest.raises(ValueError):
        h.parse_versions('__version__ = "0.3.9"', '[project]\nversion = 9\n')


@pytest.mark.parametrize('root,field,version', [
    ('baseline', 'module', '0.3.8'), ('baseline', 'project', '0.3.9'),
    ('candidate', 'module', '0.3.8'), ('candidate', 'project', '0.3.8'),
])
def test_package_and_module_versions_must_both_match_each_frozen_role(root, field, version):
    records = dict(baseline=dict(module='0.3.7', project='0.3.7'),
                   candidate=dict(module='0.3.9', project='0.3.9'))
    assert h.CANDIDATE_VERSION == '0.3.9'
    assert not h.version_faults(records)
    records[root][field] = version
    assert 'package/module version:' + root in h.version_faults(records)


def test_version_root_inventory_cannot_be_aliased_or_omitted():
    records = dict(baseline=dict(module='0.3.7', project='0.3.7'),
                   candidate=dict(module='0.3.9', project='0.3.9'))
    del records['baseline']
    assert 'version root inventory' in h.version_faults(records)
    records['held'] = dict(module='0.3.7', project='0.3.7')
    assert 'version root inventory' in h.version_faults(records)


def record(mode='shared'):
    numerical = dict(value='0x1.0000000000000p-1', empty=[])
    counts = dict(shared_forward=9, shared_backward=3, shared_rescale=12) if mode == 'shared' else dict(exact_forward=3)
    return dict(schema=h.mechanism.SCHEMA, case='fixture', mode=mode, seed=17,
        fixture=dict(bound=True), reference_program=dict(forward_steps=3, reverse_steps=1),
        runtime={key: 'same' for key in ('python', 'numpy', 'machine', 'byteorder', 'thread_environment',
                                      'native_modules', 'mapped_numerical_libraries')},
        truth_faults=[], numerical=numerical, numerical_sha256=h.mechanism.fixed.digest(numerical),
        instrumented_counts=counts)


def test_numeric_bit_difference_remains_visible_even_with_a_correct_new_digest(monkeypatch):
    monkeypatch.setattr(h.mechanism, 'plan_faults', lambda value: [])
    left = record()
    assert h.compare(left, deepcopy(left))['status'] == 'IDENTICAL'
    right = deepcopy(left)
    right['numerical']['value'] = '0x1.0000000000001p-1'
    right['numerical_sha256'] = h.mechanism.fixed.digest(right['numerical'])
    assert h.compare(left, right)['status'] == 'DIFFERENT'
    right['numerical_sha256'] = '0' * 64
    assert h.compare(left, right)['status'] == 'INVALID'


def test_independent_truth_plan_and_runtime_checks_are_not_waived(monkeypatch):
    monkeypatch.setattr(h.mechanism, 'plan_faults', lambda value: [])
    left = record()
    right = deepcopy(left); right['truth_faults'] = ['normalizer mismatch']
    assert 'independent truth' in h.compare(left, right)['reasons']
    right = deepcopy(left); right['runtime']['numpy'] = 'different'
    assert 'runtime.numpy' in h.compare(left, right)['reasons']
    monkeypatch.setattr(h.mechanism, 'plan_faults', lambda value: ['global mass missing'])
    result = h.compare(left, deepcopy(left))
    assert result['status'] == 'INVALID'
    assert 'baseline plan global mass missing' in result['reasons']
    assert 'candidate plan global mass missing' in result['reasons']


@pytest.mark.parametrize('mode,key', [('shared', 'shared_forward'), ('shared', 'shared_backward'), ('exact', 'exact_forward')])
def test_two_identically_wrong_operation_counts_cannot_pass(mode, key, monkeypatch):
    monkeypatch.setattr(h.mechanism, 'plan_faults', lambda value: [])
    left = record(mode); left['instrumented_counts'][key] += 1
    assert h.compare(left, deepcopy(left))['status'] == 'INVALID'


def test_arithmetic_identity_does_not_hide_a_paired_counter_difference(monkeypatch):
    monkeypatch.setattr(h.mechanism, 'plan_faults', lambda value: [])
    left = record(); right = deepcopy(left)
    right['instrumented_counts']['shared_rescale'] += 1
    compared = h.compare(left, right)
    assert compared['status'] == 'IDENTICAL'
    assert compared['counter_gate'] == 'FAIL'
    assert compared['diagnostic_only'] is True
    assert compared['performance_claim'] is False


def test_original_24_cell_inventory_and_nonvacuous_seed_repetition_are_preserved():
    planned = h.jobs()
    assert len(planned) == len({job['job'] for job in planned}) == 24
    assert {job['outer_seconds'] for job in planned} == {8}
    assert Counter(job['seed'] for job in planned) == {17: 20, 23: 4}
    pairs = Counter((job['mode'], job['case'], job['seed']) for job in planned)
    assert set(pairs.values()) == {2}
    assert {(job['mode'], job['arm']) for job in planned if job['seed'] == 23} == {
        ('shared', 'baseline'), ('shared', 'candidate'), ('exact', 'baseline'), ('exact', 'candidate')}
    assert {job['case'] for job in planned if job['seed'] == 23} == {'branch_single'}


def test_jobs_and_arithmetic_comparison_logic_are_unchanged_from_initial14():
    directory = Path(h.__file__).parent
    def functions(path):
        tree = ast.parse(path.read_text())
        return {node.name: ast.dump(node, include_attributes=False) for node in tree.body
                if isinstance(node, ast.FunctionDef) and node.name in ('jobs', 'compare')}
    assert functions(directory / 'return_arithmetic14_final.py') == functions(directory / 'return_arithmetic14.py')
