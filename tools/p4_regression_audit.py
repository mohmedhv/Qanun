"""Compare existing frozen regression reports without running or tuning retrieval."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OLD = ROOT / 'eval/p4/week5_grounding_regression.json'
NEW = ROOT / 'eval/p4/week5_grounding_after_ingestion.json'

def run():
    a,b = (json.loads(p.read_text(encoding='utf-8-sig')) for p in (OLD,NEW))
    for key in ('protocol','dataset_sha256','k','threshold','undated_policy'):
        if a.get(key)!=b.get(key):
            raise ValueError('Incompatible report field: '+key)
    assert a['protected_inputs_unchanged'] and b['protected_inputs_unchanged']
    old={r['question_id']:r for r in a['per_question']}
    new={r['question_id']:r for r in b['per_question']}
    assert set(old)==set(new)
    print('RUN DATES:',a['run_date'],b['run_date'])
    print('RRF threshold:',a['threshold'],'maximum:',2/61)
    print('CHANGED INPUT HASHES:',[k for k in sorted(set(a['input_sha256'])|set(b['input_sha256'])) if a['input_sha256'].get(k)!=b['input_sha256'].get(k)])
    for qid in ('IQ02','IQ03','IQ04'):
        print('\n'+qid)
        for label,row in [('BEFORE',old[qid]),('AFTER',new[qid])]:
            print(label,'date:',row['baseline_as_of'],'gold:',row['expected_cite_ids'],'gate:',row['week5']['reason'])
            for t in row['baseline_trace']:
                s=t.get('signals',{});v=t.get('verification',{})
                print(' ',t.get('rank'),t.get('cite_id'),'RRF:',s.get('score'),'BM25 rank:',s.get('bm25_rank'),'E5 rank:',s.get('semantic_rank'),'evidence:',v.get('status'),v.get('reason'))
        if old[qid]['baseline_as_of']!=new[qid]['baseline_as_of']:
            print('CAUTION: different as-of dates; not a controlled corpus-only comparison.')
    print('\nRead-only corpus presence check:')
    import sqlite3
    p=ROOT/'data/db/qanun.db'
    with sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True) as con:
        for table,col in [('articles','article_id'),('versions','article_id'),('chunks','article_id')]:
            print(table,con.execute(f'SELECT count(*) FROM {table} WHERE {col}=?',('ordonnance-97-03-art-2',)).fetchone()[0])
    print('No benchmark edits, calibration changes or model calls.')
if __name__=='__main__': run()
