"""Conservative, opt-in P4 handoff policy; no legal-answer approval.

Use the existing Week 4 V1 calibration on ORIGINAL hybrid ranking only.
No threshold is fitted on independent questions or Week 5 smoke cases.
"""
from math import isfinite

from src.search.abstention_decision import decide_abstention

# Historical development calibration: eval/p4/week4_abstention_calibration.json.
WEEK4_RRF_THRESHOLD = 0.03278688524590164


def _source_backed(candidate, as_of):
    v = candidate.get('evidence_verification', {})
    return (not candidate.get('graph_expanded') and bool(candidate.get('cite_id'))
            and v.get('status') == 'source_backed'
            and v.get('eligible_for_grounding') is True
            and v.get('cite_id') == candidate.get('cite_id')
            and v.get('version_id') == candidate.get('version_id')
            and type(candidate.get('version_id')) is int
            and v.get('as_of') == as_of)


def _decision(status, reason, candidates=(), **extra):
    return dict(status=status, reason=reason,
                handoff_candidates=list(candidates),
                handoff_cite_ids=[c['cite_id'] for c in candidates],
                answer_approved=False, relevance_verified=False,
                legal_evidence_verified=False, **extra)


def decide_grounding(result, *, target=None, threshold=WEEK4_RRF_THRESHOLD):
    """Return a conservative handoff, not an answer or entailment judgement.

    `target` is an identified (text_id, article_number) from the application
    layer. Never promote a lower-ranked unrelated article when the top fails.
    An explicit target only narrows identity; it does not prove sufficiency.
    """
    if (isinstance(threshold, bool) or not isinstance(threshold, (int, float))
            or not isfinite(threshold) or not 0 <= threshold <= 2 / 61):
        raise ValueError('threshold must be a finite hybrid RRF score')
    articles = [c for c in result['candidates'] if c.get('cite_id') and not c.get('graph_expanded')]
    as_of = result['as_of']
    backed = [c for c in articles if _source_backed(c, as_of)]
    info = dict(source_backed_cite_ids=[c['cite_id'] for c in backed],
                threshold=threshold, threshold_origin='week4_v1_development' if threshold == WEEK4_RRF_THRESHOLD else 'caller_supplied')
    if target is not None:
        matches = [c for c in backed if (c.get('text_id'), c.get('number')) == target]
        if not matches:
            return _decision('review_required', 'explicit_target_not_source_backed', **info)
        return _decision('ready_for_p5_review', 'explicit_target_identity_and_source_match', matches[:1], **info)
    if not articles:
        return _decision('abstain', 'no_article_candidate', **info)
    if not backed:
        return _decision('abstain', 'no_source_backed_candidate', **info)
    top = articles[0]
    if not _source_backed(top, as_of):
        return _decision('review_required', 'top_candidate_not_source_backed_no_promotion', **info)
    # BM25 and E5 scores are not RRF; do not compare across scales.
    if top.get('method') != 'hybrid':
        return _decision('review_required', 'uncalibrated_retrieval_method', **info)
    score = top.get('score')
    if (isinstance(score, bool) or not isinstance(score, (int, float))
            or not isfinite(score) or not 0 <= score <= 2 / 61):
        return _decision('review_required', 'invalid_retrieval_score', **info)
    try:
        decision = decide_abstention(articles, threshold)
    except (ValueError, TypeError, KeyError, OverflowError):
        return _decision('review_required', 'invalid_retrieval_score', **info)
    if decision['abstained']:
        return _decision('review_required', 'below_existing_development_threshold', relevance_gate=decision, **info)
    return _decision('ready_for_p5_review', 'top_source_backed_and_v1_gate_passed', [top], relevance_gate=decision, **info)
