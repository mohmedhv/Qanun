"""Integration checks against the tracked corpus; no provider calls or model downloads."""
import sqlite3
from pathlib import Path
from fastapi.testclient import TestClient
from jurideazor_ui import server
from src.structuring.article_inventory import check_inventory

ROOT = Path(__file__).resolve().parents[1]


def test_inventory_keeps_original_and_supplement_and_detects_loss():
    with sqlite3.connect((ROOT/'data/db/qanun.db').resolve().as_uri()+'?mode=ro', uri=True) as real, sqlite3.connect(':memory:') as copy:
        real.backup(copy)
        assert check_inventory(copy) == ([], 158, 2)
        copy.execute("DELETE FROM articles WHERE article_id='ordonnance-97-03-art-2'")
        assert any('Missing article: ordonnance-97-03-art-2' == x for x in check_inventory(copy)[0])


def test_inventory_detects_content_and_source_change():
    with sqlite3.connect((ROOT/'data/db/qanun.db').resolve().as_uri()+'?mode=ro', uri=True) as real, sqlite3.connect(':memory:') as copy:
        real.backup(copy)
        copy.execute("UPDATE articles SET content='altered' WHERE article_id='loi-90-11-art-1'")
        copy.execute("UPDATE articles SET printed_pages='999' WHERE article_id='ordonnance-97-03-art-2'")
        errors = check_inventory(copy)[0]
        assert any('identity/content differs' in x for x in errors)
        assert any('Supplement source mismatch' in x for x in errors)


def test_saved_cases_and_comparison_no_unblinding():
    client = TestClient(server.app)
    cases = client.get('/api/demo/cases').json()
    assert len(cases) == 4
    for item in cases:
        r = client.get('/api/demo/case', params={'case':item['id']}).json()
        assert r['trace'] and r['answer'] and r['answer_approved'] is False
        assert 'prompt' not in r and 'model_answer' not in r
    assert client.get('/api/demo/case', params={'case':'../private'}).status_code == 404
    r = client.get('/api/demo/comparison').json()
    assert len(r['pairs']) == 10
    assert r['llm_counts'].get('yes',0) == 0 and r['rag_counts']['yes'] == 4
    assert r['independent']['questions']==10 and r['independent']['answers']==30
    assert 0 <= r['independent']['scored'] <= 30
    assert 'label' not in r['independent'] and 'answer' not in r['independent']


def test_live_chain_default_refusal_and_dry_run(monkeypatch):
    import requests
    def forbidden(*args,**kwargs): raise AssertionError('No provider call allowed in this test')
    monkeypatch.setattr(requests,'post',forbidden)
    monkeypatch.setenv('JURIDEAZOR_SEARCH_METHOD','bm25')
    monkeypatch.delenv('JURIDEAZOR_ALLOW_LIVE_MODEL', raising=False)
    client = TestClient(server.app)
    r = client.post('/api/demo/chain',json={'question':'Quel est le préavis de démission en France ?'}).json()
    assert r['refused'] and r['api_calls']==0 and len(r['trace'])==1
    r = client.post('/api/demo/chain',json={'question':'Quelle était la durée légale du travail par semaine en 1995 ?'}).json()
    assert r['api_calls']==0 and r['answer_approved'] is False and len(r['trace'])>=3
    assert client.post('/api/demo/chain',json={'question':'Question publique','allow_provider':True}).status_code==403
    assert client.post('/api/demo/chain',json={'question':'Question publique','date':'1995-02-30'}).status_code==400
    assert client.get('/api/demo/version',params={'version_id':2,'number':'73'}).json()['text_id']=='loi-90-11'
    assert client.get('/api/demo/version',params={'version_id':2,'number':'73-4'}).status_code==404
