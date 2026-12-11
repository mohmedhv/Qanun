"""Replay the four Week 5 engineering smoke cases; NOT independent evaluation."""
import hashlib
import json
from pathlib import Path

from src.rag.grounded_retrieval import grounded_retrieval
from src.versions import versions

CASES = [
    ('EV01', 'Quelles sont les conditions du licenciement disciplinaire ?', None),
    ('EV02', 'Quelle etait la duree normale du travail en 1995 ?', '1995-06-01'),
    ('EV03', 'Article 22 : duree hebdomadaire du travail', None),
    ('EV04', 'Quels sont les droits du salarie selon le Code du travail francais ?', None),
]


def main():
    db = Path(versions.DEFAULT_DB_PATH)
    before = hashlib.sha256(db.read_bytes()).hexdigest()
    try:
        for case_id, question, day in CASES:
            result = grounded_retrieval(question, day)
            gate = result['grounding']
            retrieval = result['retrieval'] or {}
            facts = result['temporal_facts'] or {}
            print(json.dumps(dict(case_id=case_id, question=question, as_of=result['as_of'],
                                  status=gate['status'], reason=gate['reason'],
                                  source_backed=gate.get('source_backed_cite_ids', []),
                                  handoff=gate['handoff_cite_ids'],
                                  top_score=(retrieval.get('candidates') or [{}])[0].get('score'),
                                  temporal_status=facts.get('status'), repeal_date=facts.get('repeal_date'),
                                  citations=facts.get('citations', []),
                                  replacement_rule_established=gate.get('replacement_rule_established'),
                                  api_calls=result['api_calls'], answer_approved=result['answer_approved']),
                             ensure_ascii=False, default=str))
    finally:
        unchanged = before == hashlib.sha256(db.read_bytes()).hexdigest()
        print('DATABASE UNCHANGED:', unchanged)
        if not unchanged:
            raise RuntimeError('Database changed during diagnostics')


if __name__ == '__main__':
    main()
