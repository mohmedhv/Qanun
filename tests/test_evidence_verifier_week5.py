"""Synthetic SQLite tests, isolated from the team's real legal corpus."""
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

from src.search import search_service
from src.search.evidence_search import evidence_search
from src.search.evidence_verifier import verify_candidate
from src.versions import versions


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    path = tmp_path / 'evidence.db'
    schema = Path(__file__).resolve().parents[1] / 'src/common/schema.sql'
    source = 'https://example.invalid/official-fixture.pdf'
    with closing(sqlite3.connect(path)) as db:
        db.executescript(schema.read_text(encoding='utf-8'))
        db.executemany('INSERT INTO texts(text_id,type,number,rank_level,source_url) VALUES (?,?,?,?,?)',
                       [('test-a','loi','A',2,source), ('test-b','ordonnance','B',2,source)])
        db.executemany('''INSERT INTO versions(version_id,text_id,article_number,article_id,version_number,
                          content,valid_from,valid_to,status,repeal_date,source_url,verification_status)
                          VALUES(?,?,?,?,?,?,?,?,?,?,?,?)''', [
            (1,'test-a','2','test-a-art-2',1,'Formation ancienne.','2000-01-01','2010-12-31','replaced',None,source,'verifie_jo_officiel'),
            (2,'test-a','2','test-a-art-2',2,'Formation actuelle.','2011-01-01',None,'in_force',None,source,'verifie_jo_officiel'),
            (3,'test-b','2','test-b-art-2',1,'Orchidees.','2000-01-01','2010-12-31','repealed','2011-01-01',source,'verifie_jo_officiel'),
            (4,'test-b','3','test-b-art-3',1,'Copie.','2011-01-01',None,'in_force',None,source,'verifie_copie_publiee'),
            (5,'test-b','4','test-b-art-4',1,'Sans source.','2011-01-01',None,'in_force',None,None,'verifie_jo_officiel'),
        ])
        db.execute('''INSERT INTO articles(article_id,text_id,number,sort_key,content,paragraphs,source_url)
                      VALUES(?,?,?,?,?,?,?)''', ('test-a-art-5','test-a','5',5,'Provisoire.','[]',source))
        db.commit()
    monkeypatch.setattr(versions, 'DEFAULT_DB_PATH', path)
    monkeypatch.setattr(search_service, 'DB', path)
    monkeypatch.setattr(search_service, 'load_documents', lambda: [])
    monkeypatch.setenv('JURIDEAZOR_SEARCH_METHOD', 'bm25')
    return path, source


def candidate(corpus, vid=2):
    path, source = corpus
    with closing(sqlite3.connect(path)) as db:
        db.row_factory = sqlite3.Row
        row = dict(db.execute('SELECT * FROM versions WHERE version_id=?', (vid,)).fetchone())
    return dict(cite_id=row['article_id'], article_id=row['article_id'], text_id=row['text_id'],
                number=row['article_number'], text=row['content'], version_id=vid,
                valid_from=row['valid_from'], valid_to=row['valid_to'], source_url=row['source_url'], score=.99)


def test_verified_identity_and_wording_not_answer_approval(corpus):
    c = candidate(corpus)
    result = verify_candidate(c, '2020-01-01')
    assert result['status'] == 'source_backed'
    assert result['eligible_for_grounding'] is True
    assert result['human_review'] == 'not_established'
    assert result['legal_evidence_verified'] is False
    assert result['relevance_verified'] is False
    assert 'evidence_verification' not in c


@pytest.mark.parametrize('changes, reason', [
    ({'cite_id':'invented'}, 'citation_identity_mismatch'),
    ({'article_id':'invented','cite_id':'invented'}, 'identity_mismatch'),
    ({'version_id':3}, 'version_not_in_article_history'),
    ({'version_id':None}, 'tracked_article_missing_version_id'),
    ({'version_id':True}, 'invalid_version_id'),
    ({'valid_to':'2099-01-01'}, 'candidate_interval_mismatch'),
    ({'version_status':'repealed'}, 'candidate_version_metadata_mismatch'),
    ({'modifying_text_id':'invented'}, 'candidate_version_metadata_mismatch'),
    ({'text':'Invented wording.'}, 'wording_mismatch'),
    ({'source_url':'https://example.invalid/fake.pdf'}, 'missing_or_mismatched_source'),
    ({'source_url':None}, 'missing_or_mismatched_source'),
    ({'text_id':'test-b'}, 'identity_mismatch'),
])
def test_rejected_or_insufficient_candidate(corpus, changes, reason):
    result = verify_candidate(dict(candidate(corpus), **changes), '2020-01-01')
    assert result['reason'] == reason
    assert not result['eligible_for_grounding']


def test_temporal_boundaries(corpus):
    old = candidate(corpus, 1)
    assert verify_candidate(old, '2010-12-31')['eligible_for_grounding']
    assert verify_candidate(old, '2011-01-01')['reason'] == 'version_not_applicable'
    assert verify_candidate(old, '1999-12-31')['reason'] == 'not_yet_existing'


def test_repealed_article_cannot_ground_current_rule(corpus):
    # P3 refuses without documented repeal provenance; it must never be accepted.
    assert not verify_candidate(candidate(corpus, 3), '2011-01-01')['eligible_for_grounding']
    assert verify_candidate(candidate(corpus, 3), '2010-12-31')['eligible_for_grounding']


def test_provisional_untracked(corpus):
    c = dict(cite_id='test-a-art-5', article_id='test-a-art-5', text_id='test-a', number='5',
             text='Provisoire.', source_url=corpus[1], version_id=None)
    result = verify_candidate(c, '2020-01-01')
    assert result['status'] == 'provisional' and not result['eligible_for_grounding']


def test_missing_article(corpus):
    c = dict(cite_id='test-a-art-9', article_id='test-a-art-9', text_id='test-a', number='9',
             text='Invented.', source_url=corpus[1], version_id=None)
    assert verify_candidate(c, '2020-01-01')['reason'] == 'article_not_in_corpus'


@pytest.mark.parametrize('vid', [4, 5])
def test_non_official_or_missing_source_not_eligible(corpus, vid):
    assert not verify_candidate(candidate(corpus, vid), '2020-01-01')['eligible_for_grounding']


def test_graph_context_only():
    result = verify_candidate({'graph_expanded':True, 'score':100, 'relation_status':'verifie_jo_officiel'}, '2020-01-01')
    assert result['status'] == 'context_only' and not result['eligible_for_grounding']


def test_unavailable_database(corpus, tmp_path, monkeypatch):
    c = candidate(corpus)
    path = tmp_path / 'missing.db'
    monkeypatch.setattr(versions, 'DEFAULT_DB_PATH', path)
    result = verify_candidate(c, '2020-01-01')
    assert result['reason'] == 'verification_unavailable' and not path.exists()


def test_real_search_invokes_verifier_and_keeps_signals(corpus):
    def search_fn(question, date, k):
        return search_service.search(question, date=date, k=k)
    result = evidence_search('formation', '2020-01-01', search_fn=search_fn)
    assert result['eligible_cite_ids'] == ['test-a-art-2']
    assert result['trace'][0]['signals']['bm25_score'] > 0
    assert result['trace'][0]['signals']['semantic_score'] is None
    assert result['decision'] == 'requires_relevance_and_answer_verification'
    assert result['api_calls'] == 0


def test_trace_does_not_promote_graph_or_change_ranking(corpus):
    first = dict(candidate(corpus), source_url=None, graph_evidence=[{'relation':'mentions','relation_status':'lexical_match_unreviewed'}])
    second = candidate(corpus, 4)
    result = evidence_search('question', '2020-01-01', search_fn=lambda *a, **kw: [first, second])
    assert [x['cite_id'] for x in result['candidates']] == [first['cite_id'], second['cite_id']]
    assert result['trace'][0]['graph_evidence'][0]['role'] == 'context_only'
    assert not result['eligible_cite_ids']
