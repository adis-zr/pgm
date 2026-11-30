"""A query discount is priced only when the selected policy can execute it."""
import pytest

from pgm import InferenceRequest, switchboard
from pgm._policy_api import InferenceRequest as ReferenceRequest


@pytest.mark.parametrize(('policy', 'mode', 'queries', 'expected_mask'), [
    ('automatic', 'auto', ((2, 1), (0, 0), (2, 0)), (0, 2)),
    ('automatic', 'deterministic', ((2, 1),), (2,)),
    ('automatic', 'auto', (), ()),
    ('automatic', 'exact', ((2, 1),), None),
    ('experimental', 'auto', ((2, 1),), None),
    ('experimental', 'deterministic', ((2, 1),), None),
    ('experimental', 'exact', ((2, 1),), None),
    ('accepted', 'auto', ((2, 1),), None),
    ('automatic', 'auto', None, None),
])
def test_inspection_discounts_only_query_reverse_capable_policy(
        tmp_path, monkeypatch, policy, mode, queries, expected_mask):
    inspection_calls = []
    attempt_queries = []

    def inspect(path, **kwargs):
        inspection_calls.append(kwargs)
        # Cross the real policy's affordability boundary, so accidentally
        # applying the query price changes dispatch rather than just metadata.
        work = 1 if 'query_variables' in kwargs else 10**15
        return dict(cards=[3, 3, 3], evidence={},
                    binding={'model_sha256': 'a' * 64, 'evidence_sha256': 'b' * 64},
                    scopes=[(0, 1, 2)], n_factors=1,
                    max_effective_arity=3, pairwise_forest=False,
                    binary_pairwise_bipartite=False, hard_zero_entries=0,
                    native_forecast=dict(sum_product=work, native_bytes_estimate=1 << 20,
                                         order=[0, 1, 2],
                                         **({'query_variables': list(kwargs['query_variables'])}
                                            if 'query_variables' in kwargs else {})))

    def refuse_attempt(choice, request, deadline, directory, number):
        attempt_queries.append(request.queries)
        return None, dict(choice, outcome='REFUSED', wall_s=0)

    monkeypatch.setattr(switchboard, 'inspect_model', inspect)
    monkeypatch.setattr(switchboard, 'run_attempt', refuse_attempt)
    request_args = dict(mode=mode, queries=queries, budget=100, memory_mib=256)
    request = (InferenceRequest(tmp_path / 'mock.uai', **request_args) if policy == 'automatic'
               else ReferenceRequest(tmp_path / 'mock.uai', policy=policy, **request_args))
    result = switchboard.solve(request).to_dict()

    assert len(inspection_calls) == 1
    call = inspection_calls[0]
    if expected_mask is None:
        assert 'query_variables' not in call
        assert result['planning']['native_forecast']['sum_product'] == 10**15
        assert all('native_exact' not in (attempt.get('configuration') or {})
                   for attempt in result['attempts'])
    else:
        assert call['query_variables'] == expected_mask
        assert result['planning']['native_forecast']['sum_product'] == 1
        first = result['attempts'][0]
        assert first['backend'] == 'structural'
        assert first['configuration']['native_exact']['identity']['query_variables'] == list(expected_mask)
    assert attempt_queries and all(value == request.queries for value in attempt_queries)
    assert result['published'] == 0
    assert result['K'] == (9 if queries is None else len(queries))
    assert result['planning']['query_contract']['global_positive_mass_required'] is True
