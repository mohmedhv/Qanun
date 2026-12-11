"""Engineering tests for the opt-in pre-generation gate; no legal benchmark."""
import pytest
from src.search.grounding_policy import WEEK4_RRF_THRESHOLD, decide_grounding
from src.rag.grounded_retrieval import grounded_retrieval

DAY = '2026-12-11'


def candidate(number='73', text_id='loi-90-11', status='source_backed',
              score=WEEK4_RRF_THRESHOLD, method='hybrid'):
    cid = f'{text_id}-art-{number}'
    return dict(cite_id=cid, article_id=cid, text_id=text_id, number=number,
                version_id=1, score=score, method=method,
                evidence_verification=dict(cite_id=cid, version_id=1, status=status,
                                           eligible_for_grounding=status == 'source_backed', as_of=DAY))


def evidence(*candidates):
    return dict(candidates=list(candidates), as_of=DAY)


def unavailable(*args, **kwargs):
    pytest.fail('This route must not invoke retrieval or facts')


def test_top_supported_candidate_is_only_a_review_handoff():
    c = candidate()
    d = decide_grounding(evidence(c, candidate('12')))
    assert d['status'] == 'ready_for_p5_review'
    assert d['handoff_cite_ids'] == [c['cite_id']]
    assert not d['answer_approved'] and not d['relevance_verified']
    assert not d['legal_evidence_verified']


def test_no_promotion_of_irrelevant_lower_rank():
    d = decide_grounding(evidence(candidate('113', status='provisional'), candidate()))
    assert d['status'] == 'review_required'
    assert d['reason'] == 'top_candidate_not_source_backed_no_promotion'
    assert not d['handoff_candidates']


def test_below_existing_threshold_does_not_recalibrate():
    d = decide_grounding(evidence(candidate(score=.032002)))
    assert d['reason'] == 'below_existing_development_threshold'
    assert d['threshold'] == WEEK4_RRF_THRESHOLD
    assert not d['handoff_candidates']


@pytest.mark.parametrize('method', ['bm25', 'semantic'])
def test_non_rrf_method_not_compared_to_rrf_threshold(method):
    d = decide_grounding(evidence(candidate(method=method, score=10)))
    assert d['reason'] == 'uncalibrated_retrieval_method'


@pytest.mark.parametrize('score', [float('nan'), float('inf'), None, True, 99])
def test_invalid_score_fails_closed(score):
    assert decide_grounding(evidence(candidate(score=score)))['reason'] == 'invalid_retrieval_score'


@pytest.mark.parametrize('status', ['provisional', 'rejected', 'insufficient', 'context_only'])
def test_no_unbacked_source_passes(status):
    c = candidate(status=status)
    c['evidence_verification']['eligible_for_grounding'] = True
    assert decide_grounding(evidence(c))['status'] == 'abstain'


def test_empty_and_graph_only():
    assert decide_grounding(evidence())['status'] == 'abstain'
    assert decide_grounding(evidence(dict(candidate(), graph_expanded=True)))['status'] == 'abstain'


def test_exact_target_rejects_same_number_other_law():
    c = candidate('2', text_id='ordonnance-97-03')
    d = decide_grounding(evidence(c), target=('loi-90-11', '2'))
    assert d['status'] == 'review_required' and not d['handoff_candidates']


def test_exact_target_not_substituted_with_other_articles():
    d = decide_grounding(evidence(candidate('73'), candidate('12')), target=('loi-90-11', '22'))
    assert not d['handoff_candidates']


def test_exact_target_matches_without_changing_ranking():
    result = evidence(candidate('73'), candidate('22', score=.03))
    d = decide_grounding(result, target=('loi-90-11', '22'))
    assert d['handoff_cite_ids'] == ['loi-90-11-art-22']
    assert result['candidates'][0]['number'] == '73'
    assert not d['relevance_verified']


def test_verdict_identity_and_version_must_match_candidate():
    c = candidate()
    c['evidence_verification']['version_id'] = 9
    assert decide_grounding(evidence(c))['status'] == 'abstain'


@pytest.mark.parametrize('q', ['Quels droits selon le Code du travail francais ?', 'Article L1242-1 ?'])
def test_foreign_scope_stops_before_retrieval(q):
    d = grounded_retrieval(q, DAY, evidence_fn=unavailable, facts_fn=unavailable)
    assert d['grounding']['status'] == 'out_of_scope'
    assert d['api_calls'] == 0 and d['retrieval'] is None


@pytest.mark.parametrize('q', ['Article 2 de l ordonnance 97-03 ?', 'Article 22 et article 23 ?',
                               'Articles 22 et 23 ?', 'Comparez les règles ?', 'ما هي مدة العمل؟'])
def test_unresolved_instrument_multiple_refs_or_language(q):
    d = grounded_retrieval(q, DAY, evidence_fn=unavailable, facts_fn=unavailable)
    assert d['grounding']['status'] == 'review_required'


def test_explicit_repeal_routes_to_p3_negative_fact_only():
    def facts(text_id, number, on_date):
        assert (text_id, number, on_date) == ('loi-90-11', '22', DAY)
        return dict(text_id=text_id, article_number=number, as_of=on_date, status='repealed',
                    repeal_date='1997-03-12', citations=[dict(text_id='ordonnance-97-03', provision='Art. 8')])
    out = grounded_retrieval('Article 22 : durée du travail', DAY, evidence_fn=unavailable, facts_fn=facts)
    assert out['grounding']['status'] == 'temporal_fact_only'
    assert not out['grounding']['replacement_rule_established']
    assert out['temporal_facts']['repeal_date'] == '1997-03-12'
    assert not out['grounding']['handoff_candidates'] and out['api_calls'] == 0


def test_negative_fact_without_source_is_not_approved():
    out = grounded_retrieval('Article 22 ?', DAY, evidence_fn=unavailable,
                             facts_fn=lambda *a, **kw: dict(status='repealed', citations=[]))
    assert out['grounding']['reason'] == 'negative_temporal_evidence_incomplete'


def test_p3_failure_does_not_fall_through_to_unrelated_search():
    def missing(*a, **kw):
        raise FileNotFoundError('fixture missing')
    out = grounded_retrieval('Article 22 ?', DAY, evidence_fn=unavailable, facts_fn=missing)
    assert out['grounding']['reason'] == 'p3_facts_unavailable'


def test_year_is_propagated_using_existing_p5_convention():
    def search(question, on_date, k):
        assert on_date == '1995-12-31'
        c = candidate('22')
        c['evidence_verification']['as_of'] = on_date
        return dict(candidates=[c], as_of=on_date)
    out = grounded_retrieval('Quelle était la durée du travail en 1995 ?', evidence_fn=search)
    assert out['as_of'] == '1995-12-31'
    assert out['grounding']['status'] == 'ready_for_p5_review'


def test_hierarchy_and_change_queries_delegated_not_answered():
    for q in ['Quel décret applique article 73 ?', 'Quel texte a modifié article 73 ?',
              'Depuis 1995 quels textes ont modifié article 73 ?']:
        out = grounded_retrieval(q, DAY, evidence_fn=unavailable, facts_fn=unavailable)
        assert out['grounding']['status'] == 'delegate_to_p5_rules'


def test_stale_verification_not_reused():
    c = candidate()
    c['evidence_verification']['as_of'] = '1995-01-01'
    assert decide_grounding(evidence(c))['status'] == 'abstain'


def test_retrieval_date_mismatch_stops_handoff():
    out = grounded_retrieval('Duree du travail ?', '1995-01-01',
                             evidence_fn=lambda *a, **kw: evidence(candidate()))
    assert out['grounding']['reason'] == 'retrieval_date_mismatch'
