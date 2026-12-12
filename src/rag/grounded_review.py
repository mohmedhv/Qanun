"""Opt-in P4/P5 review preview: date resolution, evidence trace and prompt.

Never invokes a model, reads a model cache, or approves a legal answer.
The legacy P5 chain and frozen regression protocol are intentionally unchanged.
"""
import argparse
import json
import re
import unicodedata
from datetime import date

from eval.rag_pipeline import build_prompt
from src.rag.grounded_retrieval import grounded_retrieval
from src.search.evidence_verifier import verify_candidate
from src.search.preprocessing import tokenize

MONTHS = {m: i for i, m in enumerate(
    'janvier fevrier mars avril mai juin juillet aout septembre octobre novembre decembre'.split(), 1)}
FRENCH_DATE = re.compile(r'\b(\d{1,2})(?:er)?\s+(' + '|'.join(MONTHS) + r')\s+(\d{4})\b')
ISO_DATE = re.compile(r'(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)')
YEAR_CONTEXT = re.compile(r"\b(?:en|pendant|depuis|avant|apres|au cours de|a partir de)\s+(?:l['’]annee\s+)?((?:19|20)\d{2})\b")
RANGE = re.compile(r'\b(?:depuis|entre|jusqu[’\']au|avant|apres|a partir du)\s+(?:le\s+)?(?:\d{1,2}(?:er)?\s+\w+\s+\d{4}|\d{4}-\d{2}-\d{2})\b')


def resolve_review_date(question, on_date=None):
    """Resolve point dates only; intervals and conflicting dates need review."""
    normalized = ''.join(c for c in unicodedata.normalize('NFKD', question.lower())
                         if not unicodedata.combining(c))
    dates = set()
    try:
        supplied = None if on_date is None else date.fromisoformat(str(on_date)).isoformat()
        for match in ISO_DATE.finditer(normalized):
            dates.add(date.fromisoformat(match.group()).isoformat())
        for d, m, y in FRENCH_DATE.findall(normalized):
            dates.add(date(int(y), MONTHS[m], int(d)).isoformat())
    except ValueError:
        return dict(status='review_required', reason='invalid_calendar_date', on_date=None)
    if re.search(r'(?<!\d)\d{1,2}/\d{1,2}/\d{2,4}(?!\d)', normalized):
        return dict(status='review_required', reason='unsupported_numeric_date_format', on_date=None)
    if len(dates) > 1 or RANGE.search(normalized):
        return dict(status='review_required', reason='multiple_dates_or_interval', on_date=None)
    extracted = next(iter(dates), None)
    years = set(YEAR_CONTEXT.findall(normalized))
    resolved = supplied or extracted
    if supplied and extracted and supplied != extracted:
        return dict(status='review_required', reason='conflicting_explicit_dates', on_date=None)
    if len(years) > 1 or (resolved and years - {resolved[:4]}):
        return dict(status='review_required', reason='conflicting_year_context', on_date=None)
    return dict(status='resolved', reason='caller_date' if supplied else 'question_point_date' if extracted
                else 'legacy_router_date_convention', on_date=resolved)


def _overlap(question, candidate):
    q, c = set(tokenize(question)), set(tokenize(candidate.get('text', '')))
    return dict(shared_tokens=sorted(q & c), unmatched_query_tokens=sorted(q - c),
                interpretation='lexical diagnostic only; not relevance or entailment')


def _review_route(question, on_date=None, k=5):
    # Only the opt-in review adapter uses exact identity lookup. The frozen
    # hybrid regression route and legacy P5 production chain stay unchanged.
    return grounded_retrieval(question, on_date=on_date, k=k, exact_lookup=True)


def grounded_review(question, on_date=None, k=5, *, route_fn=_review_route,
                    verify_fn=verify_candidate):
    """Build an offline P5 review packet, not a callable model endpoint."""
    if not isinstance(question, str) or not question.strip():
        raise ValueError('question must be non-empty')
    if type(k) is not int or k < 1:
        raise ValueError('k must be a positive integer')
    resolution = resolve_review_date(question, on_date)
    packet = dict(question=question, requested_date=on_date, date_resolution=resolution,
                  status='review_required', reason=resolution['reason'], as_of=None,
                  routing=None, retrieval_trace=[], temporal_facts=None, evidence=[],
                  lexical_diagnostics=[], prompt_preview=None, api_calls=0,
                  answer_approved=False, relevance_verified=False, answer=None)
    if resolution['status'] != 'resolved':
        return packet
    routed = route_fn(question, on_date=resolution['on_date'], k=k)
    if resolution['on_date'] and routed['as_of'] != resolution['on_date']:
        packet.update(reason='resolved_date_not_preserved')
        return packet
    gate = routed['grounding']
    retrieved = routed.get('retrieval') or {}
    packet.update(status=gate['status'], reason=gate['reason'], as_of=routed['as_of'],
                  routing=routed.get('routing'), retrieval_trace=retrieved.get('trace', []),
                  temporal_facts=routed.get('temporal_facts'))
    packet['lexical_diagnostics'] = [dict(cite_id=c.get('cite_id'), **_overlap(question, c))
                                     for c in retrieved.get('candidates', []) if not c.get('graph_expanded')]
    if gate['status'] != 'ready_for_p5_review':
        return packet
    candidates = gate.get('handoff_candidates', [])
    ids = gate.get('handoff_cite_ids', [])
    if (not candidates or ids != [c.get('cite_id') for c in candidates]
            or len(set(ids)) != len(ids) or any(not cid for cid in ids)):
        packet.update(status='review_required', reason='inconsistent_handoff')
        return packet
    # Check again at the prompt boundary; a stale/modified candidate cannot pass.
    evidence = []
    for c in candidates:
        v = verify_fn(c, routed['as_of'])
        if (v.get('status') != 'source_backed' or v.get('eligible_for_grounding') is not True
                or v.get('cite_id') != c.get('cite_id') or v.get('version_id') != c.get('version_id')
                or v.get('as_of') != routed['as_of'] or not v.get('citations') or c.get('graph_expanded')):
            packet.update(status='review_required', reason='handoff_reverification_failed')
            return packet
        evidence.append(dict(cite_id=c['cite_id'], text_id=c['text_id'], article_number=c['number'],
                             version_id=c['version_id'], citations=v['citations'], verification=v))
    # P5 legacy citation checker uses bare numbers. Never preview ambiguous numbers.
    if len({c['number'] for c in candidates}) != len(candidates):
        packet.update(status='review_required', reason='ambiguous_bare_article_numbers')
        return packet
    packet['evidence'] = evidence
    # Graph context stays in trace; it is not injected as verified legal facts.
    packet['prompt_preview'] = build_prompt(question, candidates, with_versions=True,
                                            question_date=routed['as_of'], facts='') + (
        '\n\nCONTRÔLE P4 : les extraits sont vérifiés dans le corpus, mais leur pertinence '
        'et la suffisance de la réponse restent à vérifier. Ne déduis pas une règle absente. '
        'Cite le texte et le numéro exacts; signale toute insuffisance.\n' +
        '\n'.join(f"{e['cite_id']} (version {e['version_id']}): " +
                  '; '.join(f"{s.get('text_id')} {s.get('provision')} {s.get('source_url')}"
                            for s in e['citations']) for e in evidence))
    return packet


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('question')
    p.add_argument('--date')
    p.add_argument('--k', type=int, default=5)
    args = p.parse_args()
    print(json.dumps(grounded_review(args.question, args.date, args.k), ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
