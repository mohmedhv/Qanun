"""Opt-in application adapter joining P5 routing, P3 facts and P4 evidence.

No model calls, no default P5 chain modification. A ready handoff still
requires relevance/answer verification. Explicit negative temporal facts
are not interchangeable with an active article or its replacement rule.
"""
import argparse
import json
import re
import sqlite3
from datetime import date

from eval.citation_verifier import ARTICLE_RE, FRENCH_RE, _norm_number
from src.rag.chain import parse_rules
from src.rag.graph_answer import TEXT_ID
from src.search.evidence_search import evidence_search
from src.search.grounding_policy import WEEK4_RRF_THRESHOLD, decide_grounding
from src.versions.rules import article_facts
from src.versions.versions import get_version

# Conservative routing guard, not a complete multilingual legal parser.
ARABIC = re.compile(r'[\u0600-\u06ff]')
COMPARATIVE = re.compile(r'\b(?:compar(?:er|aison|ez|atif|ative)|versus|vs\.?|diff[ée]rence entre)\b', re.I)
INSTRUMENT = re.compile(r'\b(?:loi|ordonnance|d[ée]cret|arr[êe]t[ée]|circulaire|code)\b', re.I)
LAW_90_11 = re.compile(r'\bloi\s*(?:n[°ºo]\s*)?90\s*[-‑–]\s*11\b', re.I)
GRAPH_INTENT = re.compile(r'\b(?:modifi[ée]\w*|abrog[ée]\w*|ajout[ée]\w*|hi[ée]rarchie)\b', re.I)


def exact_article_evidence(question, target, as_of, facts):
    """Resolve a single known identity from P3, then run the existing verifier.

    An exact lookup is not a hybrid ranking or an entailment judgement.
    Never fall back to another article if the requested version is unavailable.
    """
    def retrieve(q, date=None, k=5):
        if (facts.get('text_id'), facts.get('article_number'), facts.get('as_of')) != (*target, as_of):
            return []
        if facts.get('status') != 'in_force' or facts.get('wording_review_required') or not facts.get('wording'):
            return []
        row = get_version(*target, as_of)
        if not row or (row.get('text_id'), row.get('article_number')) != target:
            return []
        if (row.get('article_id'), row.get('version_id'), row.get('content')) != (facts.get('article_id'), facts.get('version'), facts.get('wording')):
            return []
        return [dict(cite_id=row['article_id'], article_id=row['article_id'],
                     text_id=row['text_id'], number=row['article_number'],
                     chunk_id=f"p3-exact-{row['version_id']}", text=row['content'],
                     source_url=row['source_url'], version_id=row['version_id'],
                     valid_from=row['valid_from'], valid_to=row['valid_to'],
                     version_status=row['status'], modifying_text_id=row['modifying_text_id'],
                     repealing_text_id=row['repealing_text_id'], method='exact_article_lookup',
                     score=None, graph_evidence=[], version_verified=False)]
    return evidence_search(question, on_date=as_of, k=1, search_fn=retrieve)


def grounded_retrieval(question, on_date=None, k=5, *, threshold=WEEK4_RRF_THRESHOLD,
                       evidence_fn=evidence_search, facts_fn=article_facts,
                       exact_lookup=False):
    if not isinstance(question, str) or not question.strip():
        raise ValueError('question must be non-empty')
    if type(k) is not int or k < 1:
        raise ValueError('k must be a positive integer')
    routing = parse_rules(question, on_date)
    day = routing['question_date']
    as_of = date.fromisoformat(day).isoformat() if day else date.today().isoformat()
    out = dict(question=question, requested_date=on_date, as_of=as_of,
               routing=routing, retrieval=None, temporal_facts=None,
               api_calls=0, answer_approved=False)

    def finish(status, reason, **extra):
        out['grounding'] = dict(status=status, reason=reason, handoff_candidates=[],
                                handoff_cite_ids=[], answer_approved=False,
                                relevance_verified=False, legal_evidence_verified=False, **extra)
        return out

    if routing['route'] == 'refuse' or FRENCH_RE.search(question):
        return finish('out_of_scope', 'explicit_foreign_law_signal')
    if ARABIC.search(question) or COMPARATIVE.search(question):
        return finish('review_required', 'scope_or_language_requires_review')
    if routing['route'] in ('amended_since', 'hierarchy'):
        return finish('delegate_to_p5_rules', 'specialized_graph_or_hierarchy_route')
    # P5's reference parser defaults to Law 90-11; never silently apply that
    # default to a question explicitly naming another instrument.
    refs = list(dict.fromkeys(_norm_number(n) for n in ARTICLE_RE.findall(question)))
    if len(refs) > 1 or re.search(r'\b(?:articles|arts\.)\s*\d', question, re.I):
        return finish('review_required', 'multiple_or_ambiguous_article_references')
    target = None
    if refs:
        if INSTRUMENT.search(LAW_90_11.sub('', question)):
            return finish('review_required', 'instrument_identity_requires_resolution')
        target = (TEXT_ID, refs[0])
        out['target'] = dict(text_id=target[0], article_number=target[1],
                             scope='explicit_law_90_11' if LAW_90_11.search(question) else 'default_law_90_11')
        if GRAPH_INTENT.search(question):
            return finish('delegate_to_p5_rules', 'explicit_article_graph_intent')
        try:
            facts = facts_fn(*target, on_date=as_of)
        except (OSError, sqlite3.Error, ValueError, KeyError, IndexError, TypeError) as exc:
            return finish('review_required', 'p3_facts_unavailable', error_type=type(exc).__name__)
        out['temporal_facts'] = facts
        if facts.get('status') in ('repealed', 'not_yet_existing'):
            if (facts.get('text_id'), facts.get('article_number'), facts.get('as_of')) != (*target, as_of) or not facts.get('citations'):
                return finish('review_required', 'negative_temporal_evidence_incomplete')
            return finish('temporal_fact_only', 'explicit_target_not_in_force',
                          replacement_rule_established=False)
    if target is not None and exact_lookup:
        try:
            out['retrieval'] = exact_article_evidence(question, target, as_of, facts)
        except (OSError, sqlite3.Error, ValueError, KeyError, IndexError, TypeError) as exc:
            return finish('review_required', 'exact_article_lookup_unavailable', error_type=type(exc).__name__)
    else:
        out['retrieval'] = evidence_fn(question, on_date=day, k=k)
    if out['retrieval'].get('as_of') != as_of:
        return finish('review_required', 'retrieval_date_mismatch')
    out['grounding'] = decide_grounding(out['retrieval'], target=target, threshold=threshold)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('question')
    parser.add_argument('--date')
    parser.add_argument('--k', type=int, default=5)
    args = parser.parse_args()
    print(json.dumps(grounded_retrieval(args.question, args.date, args.k), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
