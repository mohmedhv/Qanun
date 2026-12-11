"""Opt-in Week 5 retrieval trace. No LLM calls or changes to legacy ranking."""
import argparse
import json
from datetime import date

from src.search.citation_first_graph_search import citation_first_graph_search
from src.search.evidence_verifier import verify_candidate


def evidence_search(question, on_date=None, k=5, *, search_fn=None):
    """Invoke P4 retrieval and the verifier, preserving rank and graph context.

    This is a diagnostic handoff, not an answer/abstention classifier.
    An eligible article can still be irrelevant to the user's question.
    """
    if not isinstance(question, str) or not question.strip():
        raise ValueError('question must be non-empty')
    if type(k) is not int or k < 1:
        raise ValueError('k must be a positive integer')
    day = date.today().isoformat() if on_date is None else date.fromisoformat(str(on_date)).isoformat()
    # Preserve undated P4 search semantics: provisional candidates remain visible.
    retrieve = search_fn or citation_first_graph_search
    results = retrieve(question, date=on_date, k=k)
    candidates, trace = [], []
    for rank, candidate in enumerate(results, 1):
        verdict = verify_candidate(candidate, day)
        record = dict(candidate, evidence_verification=verdict)
        candidates.append(record)
        trace.append(dict(rank=rank, cite_id=candidate.get('cite_id'),
                          signals={key: candidate.get(key) for key in
                                   ('method', 'score', 'bm25_rank', 'bm25_score', 'semantic_rank', 'semantic_score')},
                          graph_evidence=[dict(edge, role='context_only') for edge in candidate.get('graph_evidence', [])],
                          verification=verdict))
    return dict(question=question, requested_date=on_date, as_of=day,
                candidates=candidates, trace=trace,
                eligible_cite_ids=[r['cite_id'] for r in candidates if r['evidence_verification']['eligible_for_grounding']],
                decision='requires_relevance_and_answer_verification', api_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('question')
    parser.add_argument('--date')
    parser.add_argument('--k', type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(evidence_search(args.question, args.date, args.k), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
