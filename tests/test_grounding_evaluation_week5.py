"""Synthetic regression harness checks; no benchmark fitting."""
import pytest
from eval.p4.evaluate_grounding_week5 import classify, evaluate_row, summarize
from src.search.grounding_policy import WEEK4_RRF_THRESHOLD

@pytest.mark.parametrize('gold,ids,outcome', [
    ([], [], 'none_no_handoff'), ([], ['a'], 'none_false_handoff'),
    (['a'], [], 'answerable_no_handoff'), (['a'], ['a'], 'all_expected_handed'),
    (['a','b'], ['a'], 'partial_expected_handed'),
    (['a','b'], ['a','b'], 'all_expected_handed'),
    (['a'], ['a','x'], 'unexpected_reference_handoff'),
])
def test_classify(gold, ids, outcome):
    assert classify(gold, ids) == outcome


def test_shared_ranking_and_distinct_outcomes():
    calls = []
    def retrieve(question, on_date, k):
        calls.append((question, on_date, k))
        c = dict(cite_id='a', method='hybrid', score=WEEK4_RRF_THRESHOLD,
                 evidence_verification=dict(status='source_backed', eligible_for_grounding=True))
        return dict(candidates=[c], as_of='1995-06-01', trace=[])
    def route(question, on_date, k, evidence_fn):
        r = evidence_fn(question, on_date=on_date, k=k)
        return dict(as_of=r['as_of'], retrieval=r, api_calls=0, answer_approved=False,
                    grounding=dict(status='review_required', reason='test', handoff_cite_ids=[], answer_approved=False))
    r = evaluate_row(dict(question_id='X', question='question', date='1995-06-01', expected_cite_id='a;b'),
                     evidence_fn=retrieve, route_fn=route)
    assert len(calls) == 1 and r['week5']['same_ranking_reused']
    assert r['v1']['outcome'] == 'partial_expected_handed'
    assert r['week5']['outcome'] == 'answerable_no_handoff'
    s = summarize([r])
    assert s['answerable_any_hit_at_5'] == 1 and s['answerable_full_hit_at_5'] == 0
    assert s['v1']['matching_answerable_handoffs'] == 1 and s['week5']['answerable_no_handoff'] == 1


def test_none_out_of_scope_not_counted_as_answer_approval():
    def retrieve(*args, **kwargs):
        return dict(candidates=[dict(cite_id='a', method='hybrid', score=WEEK4_RRF_THRESHOLD)], as_of='2026-12-11', trace=[])
    r = evaluate_row(dict(question_id='X', question='Selon le Code du travail francais ?', date='', expected_cite_id='NONE'), evidence_fn=retrieve)
    assert r['v1']['outcome'] == 'none_false_handoff'
    assert r['week5']['status'] == 'out_of_scope'
    assert r['week5']['outcome'] == 'none_no_handoff'
    assert not r['week5']['retrieval_invoked']
    assert not r['week5']['answer_approved']


def test_uncalibrated_baseline_rejected():
    with pytest.raises(ValueError, match='hybrid RRF'):
        evaluate_row(dict(question_id='X', question='test', expected_cite_id='a'),
                     evidence_fn=lambda *a, **kw: dict(candidates=[dict(cite_id='a', method='bm25')]))
