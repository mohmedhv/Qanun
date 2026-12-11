"""Audit a saved Stage 5 A/B report against the exact unchanged temporal corpus.

No search, embedding, LLM calls, tuning or writes to protected inputs.
Coverage measures index membership, not legal applicability or relevance.
"""
import argparse
import hashlib
import json
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REQUIRED = {'eval/p4/questions.csv', 'eval/independent/questions.csv',
            'eval/independent/FROZEN.txt', 'data/db/qanun.db',
            'data/graph/nodes.csv', 'data/graph/edges.csv'}
CHUNKS = {'data/processed/chunks.jsonl', 'data/interim/chunks.json'}


def snapshot(root, paths):
    return {name: hashlib.sha256((root / name).read_bytes()).hexdigest()
            for name in sorted(paths)}


def check_report(report, root):
    if (report.get('protocol') != 'date_query_ab_development_v1'
            or report.get('protected_inputs_unchanged') is not True
            or report.get('llm_calls') != 0):
        raise ValueError('Not an unchanged offline Stage 5 report')
    raw = report['input_sha256']
    # Stage 5 on Windows serialized relative Path objects with backslashes.
    # Accept the same exact whitelist, not extra paths or ambiguous aliases.
    if not isinstance(raw, dict):
        raise ValueError('Unexpected protected input set')
    hashes = {}
    for name, digest in raw.items():
        canonical = name.replace('\\', '/')
        if canonical in hashes:
            raise ValueError('Duplicate protected input path')
        if not isinstance(digest, str) or len(digest) != 64 or any(c not in '0123456789abcdef' for c in digest):
            raise ValueError('Invalid protected input digest')
        hashes[canonical] = digest
    if set(hashes) not in (REQUIRED | {name} for name in CHUNKS):
        raise ValueError('Unexpected protected input set')
    actual_chunks = ('data/processed/chunks.jsonl' if (root / 'data/processed/chunks.jsonl').exists()
                     else 'data/interim/chunks.json')
    if actual_chunks not in hashes or snapshot(root, hashes) != hashes:
        raise ValueError('Corpus or benchmark changed; audit the original snapshot or run a new experiment')
    return hashes


def _ids(values):
    if not isinstance(values, list) or any(not isinstance(x, str) or not x for x in values):
        raise ValueError('Expected a list of nonempty citation IDs')
    if len(values) != len(set(values)):
        raise ValueError('Duplicate citation IDs')
    return set(values)


def audit(report, available):
    day = date.fromisoformat(report['date']).isoformat()
    available = set(available)
    rows = report['per_question']
    if len(rows) != 10 or {r['question_id'] for r in rows} != {f'Q{i:03}' for i in range(1, 11)}:
        raise ValueError('Expected the ten Stage 5 development questions')
    findings = []
    for row in rows:
        if row['date'] != day:
            raise ValueError('Mismatched evaluation date')
        gold = _ids(row['expected'])
        present = gold & available
        role = ('no_expected_reference' if not gold else 'full' if present == gold
                else 'partial' if present else 'missing')
        finding = dict(question_id=row['question_id'], coverage=role,
                       expected=sorted(gold), available=sorted(present), missing=sorted(gold - present))
        for arm in ('original', 'variant'):
            item = row[arm]
            top, handed = _ids(item['top5']), _ids(item['handoff'])
            backed = _ids(item['source_backed'])
            if len(top) > 5 or top - available or backed - top or handed - backed:
                raise ValueError('Report inconsistent with the reconstructed index or evidence trace')
            if bool(handed) != (item['status'] == 'ready_for_p5_review'):
                raise ValueError('Inconsistent handoff status')
            rank = next((i for i,c in enumerate(item['top5'],1) if c in gold), None)
            if rank != item['matching_rank']:
                raise ValueError('Recorded matching rank is inconsistent')
            finding[arm] = dict(any_hit=bool(top & gold), full_hit=bool(gold) and gold <= top,
                                matching_rank=rank, handoff=bool(handed),
                                unexpected_handoff=bool(handed - gold), status=item['status'])
        findings.append(finding)
    labeled = [r for r in findings if r['expected']]
    any_covered = [r for r in labeled if r['available']]
    fully_covered = [r for r in labeled if r['coverage'] == 'full']
    summary = dict(total=len(findings), index_size=len(available), labeled=len(labeled),
                   any_covered=len(any_covered), fully_covered=len(fully_covered),
                   missing_all=sum(r['coverage']=='missing' for r in findings),
                   partially_covered=sum(r['coverage']=='partial' for r in findings),
                   no_expected_reference=len(findings)-len(labeled),
                   ranking_assessment='measurable_on_covered_subset_only' if any_covered else 'not_measurable_no_covered_questions',
                   automatic_adoption=False)
    def rate(subset, arm, field):
        return sum(r[arm][field] for r in subset)/len(subset) if subset else None
    for arm in ('original','variant'):
        summary[arm] = dict(
            raw_any_hit_at_5=rate(labeled, arm, 'any_hit'),
            covered_any_hit_at_5=rate(any_covered, arm, 'any_hit'),
            fully_covered_full_hit_at_5=rate(fully_covered, arm, 'full_hit'),
            covered_mrr_at_5=(sum(1/r[arm]['matching_rank'] if r[arm]['matching_rank'] else 0
                                  for r in any_covered)/len(any_covered) if any_covered else None),
            handoffs=sum(r[arm]['handoff'] for r in findings),
            unexpected_handoffs=sum(r[arm]['unexpected_handoff'] for r in findings),
            uncovered_unexpected_handoffs=sum(r[arm]['unexpected_handoff'] for r in labeled if not r['available']))
    return dict(protocol='date_query_coverage_audit_v1', date=day, summary=summary,
                per_question=findings, limitations='Index membership is not legal applicability. Labels were artificially dated and not revalidated. No independent accuracy or final answer grading.', llm_calls=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--report', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if Path.cwd().resolve() != ROOT:
        raise RuntimeError('Run from the repository root')
    if args.output.exists():
        raise FileExistsError(args.output)
    report_bytes = args.report.read_bytes()
    report = json.loads(report_bytes)
    hashes = check_report(report, ROOT)
    from src.search.search_service import load_documents, _versioned_documents
    available = {d['cite_id'] for d in _versioned_documents(load_documents(), report['date'])}
    result = audit(report, available)
    if snapshot(ROOT, hashes) != hashes or args.report.read_bytes() != report_bytes:
        raise RuntimeError('Protected input or original report changed')
    result.update(protected_inputs_unchanged=True, input_sha256=hashes,
                  original_report_sha256=hashlib.sha256(report_bytes).hexdigest())
    with args.output.open('x', encoding='utf-8') as f:
        json.dump(result, f, ensure_ascii=False, indent=2, allow_nan=False)
    print(json.dumps(result['summary'], indent=2))
    print('PROTECTED INPUTS UNCHANGED: True')


if __name__ == '__main__':
    main()
