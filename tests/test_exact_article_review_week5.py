"""Synthetic SQLite integration of exact identity lookup, no model or graph calls."""
from contextlib import closing
import hashlib
import sqlite3

import pytest
from src.rag.grounded_review import grounded_review
from src.rag.grounded_retrieval import grounded_retrieval
from test_evidence_verifier_week5 import corpus

DAY = '2020-01-01'


@pytest.fixture
def legal_fixture(corpus, monkeypatch):
    # Synthetic rows have no documentary ledger. Isolate that external file;
    # the actual P3 rules, version queries and P4 verifier still run.
    from src.versions import rules
    monkeypatch.setattr(rules, '_reviewed_wording', lambda row, instrument: None)
    path, source = corpus
    with closing(sqlite3.connect(path)) as db:
        db.execute('INSERT INTO texts(text_id,type,number,rank_level,source_url) VALUES (?,?,?,?,?)',
                   ('loi-90-11','loi','90-11',2,source))
        db.executemany('''INSERT INTO versions(version_id,text_id,article_number,article_id,version_number,
                       content,valid_from,valid_to,status,source_url,verification_status)
                       VALUES(?,?,?,?,?,?,?,?,?,?,?)''', [
            (61,'loi-90-11','73','loi-90-11-art-73',1,'Historical fixture.','2000-01-01','2010-12-31','replaced',source,'verifie_jo_officiel'),
            (62,'loi-90-11','73','loi-90-11-art-73',2,'Current fixture.','2011-01-01',None,'in_force',source,'verifie_jo_officiel'),
            (63,'loi-90-11','73-4','loi-90-11-art-73-4',1,'Different fixture.','2000-01-01',None,'in_force',source,'verifie_jo_officiel'),
            (64,'loi-90-11','15','loi-90-11-art-15',1,'Unverified fixture.','2000-01-01',None,'in_force',source,None),
        ])
        db.commit()
    return path


@pytest.mark.parametrize('number,day,vid,wording', [('73',DAY,62,'Current fixture.'),('73','2004-02-29',61,'Historical fixture.'),('73-4',DAY,63,'Different fixture.')])
def test_exact_identity_with_real_verifier(legal_fixture, number, day, vid, wording):
    original = hashlib.sha256(legal_fixture.read_bytes()).hexdigest()
    out = grounded_review(f'Article {number} de la loi 90-11', day)
    assert out['status'] == 'ready_for_p5_review', out['reason']
    assert out['evidence'][0]['version_id'] == vid
    assert out['evidence'][0]['cite_id'] == 'loi-90-11-art-'+number
    assert wording in out['prompt_preview']
    assert out['retrieval_trace'][0]['signals']['method'] == 'exact_article_lookup'
    assert out['retrieval_trace'][0]['signals']['score'] is None
    assert len(out['retrieval_trace']) == 1
    assert out['api_calls'] == 0 and not out['answer_approved'] and not out['relevance_verified']
    assert hashlib.sha256(legal_fixture.read_bytes()).hexdigest() == original


@pytest.mark.parametrize('number', ['15','68'])
def test_missing_or_unverified_never_creates_preview(legal_fixture, number):
    out = grounded_review(f'Article {number} de la loi 90-11', DAY)
    assert out['status'] == 'review_required' and out['prompt_preview'] is None
    assert not out['evidence']


def test_wrong_instrument_never_substituted(legal_fixture):
    out = grounded_review('Article 73 de la loi 99-11', DAY)
    assert out['reason'] == 'instrument_identity_requires_resolution'
    assert out['prompt_preview'] is None


def test_default_regression_path_still_uses_supplied_search(legal_fixture):
    called=[]
    def search(q, on_date, k):
        called.append((q,on_date,k))
        return dict(as_of=on_date,candidates=[])
    out=grounded_retrieval('Article 73 de la loi 90-11',DAY,evidence_fn=search)
    assert called and out['grounding']['status']=='review_required'


def test_exact_path_preserves_negative_temporal_facts(legal_fixture):
    out=grounded_review('Article 73 de la loi 90-11','1999-12-31')
    assert out['status']=='temporal_fact_only'
    assert out['prompt_preview'] is None
