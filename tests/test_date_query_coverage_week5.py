from copy import deepcopy
import pytest
from eval.p4.audit_date_query_coverage_week5 import audit, check_report, snapshot, REQUIRED


def fixture():
    def arm(top, handed, gold):
        return dict(top5=top, source_backed=top, handoff=handed,
                    matching_rank=next((i for i,x in enumerate(top,1) if x in gold),None),
                    status='ready_for_p5_review' if handed else 'review_required')
    rows = []
    for i in range(1,11):
        gold = [f'law-art-{i}']
        rows.append(dict(question_id=f'Q{i:03}', date='2026-12-11', expected=gold,
                         original=arm(['other-art-1'], ['other-art-1'] if i<=5 else [], gold),
                         variant=arm(['other-art-1'], ['other-art-1'] if i<=6 else [], gold)))
    return dict(date='2026-12-11',per_question=rows)


def test_zero_coverage_is_not_measurable_and_wrong_handoffs_remain_visible():
    s = audit(fixture(), {'other-art-1'})['summary']
    assert s['any_covered']==0 and s['missing_all']==10
    assert s['ranking_assessment']=='not_measurable_no_covered_questions'
    assert s['original']['raw_any_hit_at_5']==0
    assert s['variant']['covered_any_hit_at_5'] is None
    assert s['variant']['covered_mrr_at_5'] is None
    assert s['variant']['fully_covered_full_hit_at_5'] is None
    assert s['original']['unexpected_handoffs']==5
    assert s['variant']['uncovered_unexpected_handoffs']==6
    assert not s['automatic_adoption']


def test_covered_but_not_retrieved_is_ranking_failure():
    s = audit(fixture(), {'other-art-1','law-art-1'})['summary']
    assert s['any_covered']==s['fully_covered']==1
    assert s['original']['covered_any_hit_at_5']==0
    assert s['original']['covered_mrr_at_5']==0


def test_partial_and_full_coverage_have_separate_denominators():
    report = fixture()
    r=report['per_question'][0]
    r['expected'].append('missing-art-1')
    r['variant']['top5']=['other-art-1','law-art-1']
    r['variant']['matching_rank']=2
    s=audit(report, {'other-art-1','law-art-1','law-art-2'})['summary']
    assert (s['any_covered'],s['fully_covered'],s['partially_covered'])==(2,1,1)
    assert s['variant']['covered_any_hit_at_5']==0.5
    assert s['variant']['covered_mrr_at_5']==0.25
    assert s['variant']['fully_covered_full_hit_at_5']==0


def test_empty_gold_separate_from_missing():
    report=fixture(); report['per_question'][0]['expected']=[]
    s=audit(report, {'other-art-1'})['summary']
    assert s['no_expected_reference']==1 and s['missing_all']==9
    assert s['original']['unexpected_handoffs']==5


@pytest.mark.parametrize('change', ['wrong_date','wrong_rank','unknown_top','unbacked_handoff','duplicate','wrong_status','wrong_question'])
def test_inconsistent_report_rejected(change):
    report=fixture(); row=report['per_question'][0]; arm=row['original']
    if change=='wrong_date': row['date']='2025-01-01'
    elif change=='wrong_rank': arm['matching_rank']=1
    elif change=='unknown_top': arm['top5']=['unknown']
    elif change=='unbacked_handoff': arm['source_backed']=[]
    elif change=='duplicate': arm['top5']*=2
    elif change=='wrong_status': arm['status']='abstain'
    else: row['question_id']='IQ01'
    with pytest.raises(ValueError): audit(report, {'other-art-1'})


def test_changed_snapshot_rejected(tmp_path):
    names=REQUIRED|{'data/interim/chunks.json'}
    for name in names:
        p=tmp_path/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(b'original')
    report=dict(protocol='date_query_ab_development_v1',protected_inputs_unchanged=True,llm_calls=0,input_sha256=snapshot(tmp_path,names))
    assert check_report(report,tmp_path)==report['input_sha256']
    (tmp_path/'data/db/qanun.db').write_bytes(b'changed')
    with pytest.raises(ValueError,match='changed'): check_report(report,tmp_path)


def test_new_preferred_chunks_rejected(tmp_path):
    names=REQUIRED|{'data/interim/chunks.json'}
    for name in names:
        p=tmp_path/name; p.parent.mkdir(parents=True,exist_ok=True); p.write_bytes(b'original')
    report=dict(protocol='date_query_ab_development_v1',protected_inputs_unchanged=True,llm_calls=0,input_sha256=snapshot(tmp_path,names))
    p=tmp_path/'data/processed/chunks.jsonl';p.parent.mkdir(parents=True);p.write_bytes(b'new')
    with pytest.raises(ValueError,match='changed'): check_report(report,tmp_path)


def test_windows_report_paths_preserve_hash_check(tmp_path):
    names = REQUIRED | {'data/interim/chunks.json'}
    for name in names:
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b'original')
    expected = snapshot(tmp_path, names)
    report = dict(protocol='date_query_ab_development_v1', protected_inputs_unchanged=True,
                  llm_calls=0, input_sha256={k.replace('/', '\\'): v for k, v in expected.items()})
    assert check_report(report, tmp_path) == expected
    (tmp_path / 'data/db/qanun.db').write_bytes(b'changed')
    with pytest.raises(ValueError, match='changed'):
        check_report(report, tmp_path)


def test_windows_alias_cannot_duplicate_protected_path(tmp_path):
    names = REQUIRED | {'data/interim/chunks.json'}
    for name in names:
        p = tmp_path / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b'original')
    hashes = snapshot(tmp_path, names)
    hashes['data\\db\\qanun.db'] = hashes['data/db/qanun.db']
    report = dict(protocol='date_query_ab_development_v1', protected_inputs_unchanged=True,
                  llm_calls=0, input_sha256=hashes)
    with pytest.raises(ValueError, match='Duplicate'):
        check_report(report, tmp_path)


@pytest.mark.parametrize('bad_path', ['../data/db/qanun.db', 'data/./db/qanun.db', 'C:\\data\\db\\qanun.db'])
def test_noncanonical_path_rejected(tmp_path, bad_path):
    hashes = {k: '0'*64 for k in REQUIRED | {'data/interim/chunks.json'}}
    hashes[bad_path] = hashes.pop('data/db/qanun.db')
    report = dict(protocol='date_query_ab_development_v1', protected_inputs_unchanged=True,
                  llm_calls=0, input_sha256=hashes)
    with pytest.raises(ValueError, match='Unexpected'):
        check_report(report, tmp_path)
