"""Development-only A/B probe of removing a resolved trailing point date.

No production reranking, answer generation or threshold calibration.
"""
import argparse
import csv
import json
import os
import re
from collections import Counter
from pathlib import Path

from src.rag.grounded_review import resolve_review_date
from src.rag.grounded_retrieval import grounded_retrieval
from src.search.evidence_search import evidence_search
from src.search.preprocessing import tokenize
from eval.p4.evaluate_grounding_week5 import sha, classify, WEEK4_RRF_THRESHOLD

ROOT = Path(__file__).resolve().parents[2]
DEV = ROOT / 'eval/p4/questions.csv'
# Deliberately narrow: only a final, preposition-introduced point date.
MONTH = 'janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[ûu]t|septembre|octobre|novembre|d[ée]cembre'
TAIL = re.compile(r'\s+(?:le|au)\s+(?:\d{1,2}(?:er)?\s+(?:'+MONTH+r')\s+\d{4}|\d{4}-\d{2}-\d{2})\s*([?.!]?)\s*$', re.I)
RISK = re.compile(r'\b(?:depuis|entre|avant|apr[èe]s|jusqu|compar\w*|date\s+(?:de|du|d[’\']))\b|[«»“”\"]', re.I)


def retrieval_query(question, on_date):
    """Return a diagnostic variant only; preserve original text and routing."""
    resolved = resolve_review_date(question, on_date)
    if resolved['status'] != 'resolved' or not resolved['on_date']:
        return question, 'unresolved_or_non_point_date'
    if RISK.search(question):
        return question, 'ambiguous_temporal_context'
    m = TAIL.search(question)
    if not m:
        return question, 'no_supported_trailing_date'
    clean = question[:m.start()].rstrip() + m.group(1)
    if not tokenize(clean):
        return question, 'empty_retrieval_query'
    return clean, 'trailing_point_date_removed'


def compare(question, on_date, expected=(), *, evidence_fn=evidence_search, route_fn=grounded_retrieval):
    resolution = resolve_review_date(question, on_date)
    if resolution['status'] != 'resolved' or not resolution['on_date']:
        raise ValueError('A resolved point date is required for this experiment')
    day = resolution['on_date']
    clean, reason = retrieval_query(question, day)
    def run(query):
        # Scope, identity, temporal facts and all gates see the ORIGINAL question.
        # Only the retrieval function receives the experimental wording.
        def retrieve(q, on_date=None, k=5):
            if q != question or on_date != day:
                raise ValueError('Original routing or temporal filter changed')
            return evidence_fn(query, on_date=on_date, k=k)
        result = route_fn(question, on_date=day, k=5, evidence_fn=retrieve)
        gate = result['grounding']
        if result['as_of'] != day or result['api_calls'] != 0 or result['answer_approved'] or gate['answer_approved']:
            raise ValueError('Unexpected date, model call or answer approval')
        trace = (result.get('retrieval') or {}).get('trace', [])
        if any(t['signals']['method'] != 'hybrid' for t in trace):
            raise ValueError('Only hybrid RRF is compared')
        top = [t['cite_id'] for t in trace]
        backed = [t['cite_id'] for t in trace if t['verification']['status'] == 'source_backed' and t['verification']['eligible_for_grounding']]
        handoff = gate['handoff_cite_ids']
        return dict(query=query, top5=top, source_backed=backed,
                    matching_rank=next((i for i,c in enumerate(top,1) if c in expected), None),
                    status=gate['status'], reason=gate['reason'], handoff=handoff,
                    outcome=classify(expected,handoff), trace=trace)
    baseline = run(question)
    variant = run(clean) if clean != question else dict(baseline)
    return dict(question=question, date=day, expected=list(expected), variant_reason=reason,
                original=baseline, variant=variant, ranking_changed=baseline['top5'] != variant['top5'],
                handoff_changed=baseline['handoff'] != variant['handoff'])


def load_development(path=DEV):
    with path.open(encoding='utf-8-sig', newline='') as f:
        rows = [r for r in csv.DictReader(f) if r['split'] == 'dev']
    if len(rows)!=10 or len({r['question_id'] for r in rows}) != 10 or any(r['question_id'].startswith('IQ') for r in rows):
        raise ValueError('Expected the ten Week 4 development rows only')
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--date', required=True, help='Same ISO date for both arms')
    p.add_argument('--output', type=Path, required=True)
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    if Path.cwd().resolve() != ROOT:
        raise RuntimeError('Run from repository root')
    inputs = [DEV, ROOT/'eval/independent/questions.csv', ROOT/'eval/independent/FROZEN.txt', ROOT/'data/db/qanun.db', ROOT/'data/graph/nodes.csv', ROOT/'data/graph/edges.csv']
    chunks = ROOT/'data/processed/chunks.jsonl'
    inputs.append(chunks if chunks.exists() else ROOT/'data/interim/chunks.json')
    before = {x.relative_to(ROOT).as_posix():sha(x) for x in inputs}
    old = os.environ.get('JURIDEAZOR_SEARCH_METHOD')
    results = []
    try:
        os.environ['JURIDEAZOR_SEARCH_METHOD']='hybrid'
        for row in load_development():
            q = row['question'].rstrip().rstrip('?.!').rstrip() + ' le ' + args.date + ' ?'
            gold = [s.strip() for s in row['expected_cite_id'].split(';') if s.strip() and s.strip()!='NONE']
            out = compare(q,args.date,gold)
            out['question_id']=row['question_id']
            results.append(out)
            print(row['question_id'], out['original']['matching_rank'], '->', out['variant']['matching_rank'], out['original']['status'], '->',out['variant']['status'], flush=True)
    finally:
        if old is None: os.environ.pop('JURIDEAZOR_SEARCH_METHOD',None)
        else: os.environ['JURIDEAZOR_SEARCH_METHOD']=old
        if before != {x.relative_to(ROOT).as_posix():sha(x) for x in inputs}:
            raise RuntimeError('Protected input changed')
    summary = dict(total=len(results), ranking_changed=sum(r['ranking_changed'] for r in results),
                   handoff_changed=sum(r['handoff_changed'] for r in results))
    for arm in ('original','variant'):
        summary[arm]=dict(reference_matches_at_5=sum(r[arm]['matching_rank'] is not None for r in results),
                          statuses=dict(Counter(r[arm]['status'] for r in results)),
                          outcomes=dict(Counter(r[arm]['outcome'] for r in results)))
    report = dict(protocol='date_query_ab_development_v1', date=args.date, threshold=WEEK4_RRF_THRESHOLD,
                  limitations='Artificially dated development questions; existing reference labels are not validated for the chosen date. Not legal accuracy or independent evaluation. No automatic adoption.',
                  input_sha256=before, protected_inputs_unchanged=True, llm_calls=0, summary=summary, per_question=results)
    with args.output.open('x',encoding='utf-8') as f:
        json.dump(report,f,ensure_ascii=False,indent=2,allow_nan=False)
    print(json.dumps(summary,indent=2))
    print('PROTECTED INPUTS UNCHANGED: True')


if __name__=='__main__':
    main()
