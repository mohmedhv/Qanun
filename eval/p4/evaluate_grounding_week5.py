"""Frozen-set regression for P4 Week 5; no LLM, no tuning, no legal grading."""
import argparse
import csv
import hashlib
import json
import os
from collections import Counter
from datetime import date
from pathlib import Path

from src.rag.grounded_retrieval import grounded_retrieval
from src.search.abstention_decision import decide_abstention
from src.search.evidence_search import evidence_search
from src.search.grounding_policy import WEEK4_RRF_THRESHOLD

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / 'eval/independent/questions.csv'
FROZEN = ROOT / 'eval/independent/FROZEN.txt'
FROZEN_SHA = '88e97d9f8664d3de0c20e772453af9812c62d01565466162c8272a250fa6d278'
DEFAULT_OUTPUT = ROOT / 'eval/p4/week5_grounding_regression.json'
K = 5


def sha(path, canonical=False):
    content = path.read_bytes()
    return hashlib.sha256(content.replace(b'\r\n', b'\n') if canonical else content).hexdigest()


def load_frozen():
    if sha(QUESTIONS, canonical=True) != FROZEN_SHA:
        raise ValueError('Frozen dataset hash mismatch; do not change the benchmark')
    with QUESTIONS.open(encoding='utf-8-sig', newline='') as f:
        rows = list(csv.DictReader(f, strict=True))
    if len(rows) != 10 or {r['question_id'] for r in rows} != {f'IQ{i:02}' for i in range(1, 11)}:
        raise ValueError('Unexpected frozen question set')
    if sum(r['expected_cite_id'] == 'NONE' for r in rows) != 3:
        raise ValueError('Unexpected NONE count')
    return rows


def classify(expected, handed):
    """Citation-ID outcome only; missing references are not legal-answer errors."""
    expected, handed = set(expected), set(handed)
    if not expected:
        return 'none_false_handoff' if handed else 'none_no_handoff'
    if not handed:
        return 'answerable_no_handoff'
    if handed - expected:
        return 'unexpected_reference_handoff'
    return 'all_expected_handed' if expected <= handed else 'partial_expected_handed'


def evaluate_row(row, *, evidence_fn=evidence_search, route_fn=grounded_retrieval):
    q, day = row['question'], row.get('date') or None
    gold = [] if row['expected_cite_id'] == 'NONE' else list(dict.fromkeys(
        s.strip() for s in row['expected_cite_id'].split(';') if s.strip()))
    # Both policies see the same ranking when the date matches. Early routing
    # decisions intentionally bypass it. Baseline still runs for comparison.
    baseline = evidence_fn(q, on_date=day, k=K)
    candidates = [c for c in baseline['candidates'] if c.get('cite_id') and not c.get('graph_expanded')]
    if any(c.get('method') != 'hybrid' for c in candidates):
        raise ValueError('Only hybrid RRF is calibrated')
    v1 = decide_abstention(candidates, WEEK4_RRF_THRESHOLD)
    v1_ids = [] if v1['abstained'] else [v1['predicted_cite_id']]
    calls = []
    def shared_evidence(question, on_date=None, k=K):
        if question != q or k != K:
            raise ValueError('Unexpected retrieval request')
        calls.append(on_date)
        return baseline if on_date == day else evidence_fn(q, on_date=on_date, k=k)
    routed = route_fn(q, on_date=day, k=K, evidence_fn=shared_evidence)
    gate = routed['grounding']
    new_ids = gate['handoff_cite_ids']
    if routed['answer_approved'] or gate['answer_approved'] or routed['api_calls'] != 0:
        raise ValueError('Unexpected answer approval or model call')
    if bool(new_ids) != (gate['status'] == 'ready_for_p5_review'):
        raise ValueError('Inconsistent handoff state')
    top = [c['cite_id'] for c in candidates]
    backed = [c['cite_id'] for c in candidates if c.get('evidence_verification', {}).get('status') == 'source_backed'
              and c['evidence_verification'].get('eligible_for_grounding') is True]
    return dict(question_id=row['question_id'], question=q, requested_date=day,
                baseline_as_of=baseline['as_of'], routed_as_of=routed['as_of'],
                expected_cite_ids=gold, top5=top, source_backed=backed,
                expected_in_top5=[x for x in gold if x in top],
                expected_source_backed=[x for x in gold if x in backed],
                v1=dict(decision=v1, handoff_cite_ids=v1_ids, outcome=classify(gold, v1_ids)),
                week5=dict(status=gate['status'], reason=gate['reason'], handoff_cite_ids=new_ids,
                           outcome=classify(gold, new_ids), routing=routed.get('routing'),
                           temporal_facts=routed.get('temporal_facts'),
                           retrieval_invoked=bool(calls), same_ranking_reused=bool(calls) and all(d == day for d in calls),
                           answer_approved=False),
                baseline_trace=baseline['trace'],
                routed_trace=(routed.get('retrieval') or {}).get('trace', []) if any(d != day for d in calls) else None)


def summarize(rows):
    answerable = [r for r in rows if r['expected_cite_ids']]
    none = [r for r in rows if not r['expected_cite_ids']]
    summary = dict(total=len(rows), answerable=len(answerable), none=len(none),
                   answerable_any_hit_at_5=sum(bool(r['expected_in_top5']) for r in answerable),
                   answerable_full_hit_at_5=sum(set(r['expected_in_top5']) == set(r['expected_cite_ids']) for r in answerable),
                   answerable_any_source_backed=sum(bool(r['expected_source_backed']) for r in answerable),
                   answerable_all_source_backed=sum(set(r['expected_source_backed']) == set(r['expected_cite_ids']) for r in answerable),
                   week5_statuses=dict(Counter(r['week5']['status'] for r in rows)))
    for name in ('v1', 'week5'):
        outcomes = Counter(r[name]['outcome'] for r in rows)
        summary[name] = dict(outcomes=dict(outcomes), handoffs=sum(bool(r[name]['handoff_cite_ids']) for r in rows),
                             matching_answerable_handoffs=outcomes['all_expected_handed'] + outcomes['partial_expected_handed'],
                             unexpected_answerable_handoffs=outcomes['unexpected_reference_handoff'],
                             answerable_no_handoff=outcomes['answerable_no_handoff'],
                             none_no_handoff=outcomes['none_no_handoff'], none_false_handoff=outcomes['none_false_handoff'])
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if args.output.exists():
        raise FileExistsError(f'Output already exists: {args.output}; choose a new --output')
    if not args.output.parent.is_dir():
        raise FileNotFoundError('Output directory must exist')
    if Path.cwd().resolve() != ROOT:
        raise RuntimeError('Run from repository root')
    rows = load_frozen()
    # Snapshot inputs; allow only ignored embedding caches to be created.
    inputs = [QUESTIONS, FROZEN, ROOT/'data/db/qanun.db', ROOT/'data/graph/nodes.csv', ROOT/'data/graph/edges.csv']
    chunks = ROOT/'data/processed/chunks.jsonl'
    inputs.append(chunks if chunks.exists() else ROOT/'data/interim/chunks.json')
    before = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
    old = os.environ.get('JURIDEAZOR_SEARCH_METHOD')
    run_date = date.today().isoformat()
    try:
        os.environ['JURIDEAZOR_SEARCH_METHOD'] = 'hybrid'
        results = []
        for row in rows:
            result = evaluate_row(row)
            results.append(result)
            print(row['question_id'], result['v1']['outcome'], '->', result['week5']['status'], result['week5']['outcome'], flush=True)
        if date.today().isoformat() != run_date:
            raise RuntimeError('Run crossed midnight; rerun on a consistent date')
    finally:
        if old is None:
            os.environ.pop('JURIDEAZOR_SEARCH_METHOD', None)
        else:
            os.environ['JURIDEAZOR_SEARCH_METHOD'] = old
        after = {str(p.relative_to(ROOT)): sha(p) for p in inputs}
        if before != after:
            raise RuntimeError('Protected input changed during evaluation')
    summary = summarize(results)
    report = dict(protocol='week5_frozen_regression_v1', independent_new_evaluation=False,
                  metric_scope='citation ID matching and automatic handoff only; not answer correctness',
                  run_date=run_date, undated_policy='None for baseline; P5 date parser for routed policy; dates recorded per question',
                  k=K, threshold=WEEK4_RRF_THRESHOLD, dataset_sha256=FROZEN_SHA,
                  input_sha256=before, protected_inputs_unchanged=True, llm_calls=0,
                  summary=summary, per_question=results)
    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + '\n'
    with args.output.open('x', encoding='utf-8') as f:
        f.write(payload)
    print(json.dumps(summary, indent=2))
    print('PROTECTED INPUTS UNCHANGED: True')
    print('REPORT:', args.output)


if __name__ == '__main__':
    main()
