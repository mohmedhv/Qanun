"""Synthetic contract tests: no real legal data or model calls."""
import json
import sqlite3
from pathlib import Path
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from jurideazor_ui import server as s

@pytest.fixture
def client(tmp_path, monkeypatch):
    db=tmp_path/'fixture.db'
    with sqlite3.connect(db) as c:
        c.executescript('''CREATE TABLE texts(text_id TEXT,type TEXT,number TEXT,title TEXT,date_signed TEXT,jo_number TEXT,jo_date TEXT,source_url TEXT,rank_level INT,language TEXT);
        CREATE TABLE articles(article_id TEXT,text_id TEXT,number TEXT,parent_title TEXT,parent_chapter TEXT,sort_key INT,content TEXT,source_url TEXT);
        CREATE TABLE versions(version_id INT,text_id TEXT,article_number TEXT,version_number INT,valid_from TEXT,valid_to TEXT,content TEXT,status TEXT,source_url TEXT);
        CREATE TABLE relations(source_id TEXT,target_id TEXT,type TEXT);
        INSERT INTO texts VALUES('fixture-law','law','X','Synthetic fixture',NULL,NULL,NULL,NULL,2,'fr');
        INSERT INTO articles VALUES('fixture-art-1','fixture-law','1',NULL,NULL,1,'Fixture only',NULL);
        INSERT INTO versions VALUES(5,'fixture-law','1',1,'2000-01-01',NULL,'Fixture version','in_force',NULL);
        INSERT INTO relations VALUES('fixture-amendment','fixture-art-1','modifies');''')
    monkeypatch.setattr(s,'DB',db)
    monkeypatch.setattr(s,'REPORT',tmp_path/'saved.json')
    return TestClient(s.app)

def test_home_and_assets(client):
    assert 'jurideazor' in client.get('/').text
    assert client.get('/app.css').status_code==200
    assert client.get('/app.js').status_code==200
    assert client.get('/not-found').status_code==404

def test_origin(client):
    assert client.get('/',headers={'Host':'external.invalid'}).status_code==403
    assert client.post('/api/search',headers={'Origin':'https://external.invalid'},json={'question':'abc'}).status_code==403

def test_database_read_only(client):
    assert client.get('/api/status').json()['counts']==dict(texts=1,articles=1,versions=1,relations=1)
    with s.database() as c:
        with pytest.raises(sqlite3.OperationalError): c.execute('DELETE FROM texts')

def test_library_article(client):
    assert client.get('/api/library').json()[0]['text_id']=='fixture-law'
    assert client.get('/api/articles',params={'text_id':'fixture-law'}).json()[0]['number']=='1'
    a=client.get('/api/article',params={'text_id':'fixture-law','number':'1','version_id':5}).json()
    assert a['selected']['content']=='Fixture version'
    assert client.get('/api/article',params={'text_id':'fixture-law','number':'1','version_id':6}).status_code==404
    assert client.get('/api/article',params={'text_id':'wrong','number':'1','version_id':5}).status_code==404

def test_relations(client):
    assert client.get('/api/relations',params={'target':'fixture-art-1'}).json()[0]['type']=='modifies'

def test_review_contract():
    q=s.Query(question=' Article 73 ',date='2026-12-11')
    def stub(question,on_date,k):
        assert (question,on_date,k)==('Article 73','2026-12-11',5)
        return {'api_calls':0,'answer_approved':False,'answer':None,'status':'review_required'}
    assert s.review_query(q,review=stub)['result']['status']=='review_required'
    with pytest.raises(RuntimeError): s.review_query(q,review=lambda *a,**k:{'api_calls':1,'answer_approved':False,'answer':None})
    with pytest.raises(RuntimeError): s.review_query(q,review=lambda *a,**k:{'api_calls':0,'answer_approved':True,'answer':'fake'})

def test_invalid_request(client):
    assert client.post('/api/search',json={'question':'a'}).status_code==422
    assert client.post('/api/search',json={'question':'abc','date':'2026-02-30'}).status_code==400
    assert client.post('/api/search',json={'question':'abc','mode':'unknown'}).status_code==400
    assert client.post('/api/search',json={'question':'abc','extra':True}).status_code==422

def test_metrics_missing(client):
    assert client.get('/api/metrics').json()['available'] is False

def test_evaluate_cli(client):
    def fake_run(cmd,**kwargs):
        assert cmd[1:4]==['-m','eval.p4.evaluate_grounding_week5','--output']
        Path(cmd[4]).write_text(json.dumps({'protected_inputs_unchanged':True,'llm_calls':0,'summary':{'total':10}}))
        return type('Completed',(),{'returncode':0})()
    with patch.object(s.subprocess,'run',fake_run):
        r=client.post('/api/evaluate',json={})
        assert r.status_code==200 and r.json()['kind']=='live'
    assert not s.REPORT.exists()


def test_greetings_do_not_call_retrieval():
    def forbidden(*a, **kw):
        raise AssertionError('Greeting must not call search')
    for q in ['Hi', ' HELLO! ', 'Bonjour.', 'good morning']:
        result=s.review_query(s.Query(question=q),review=forbidden)['result']
        assert result['status']=='greeting' and result['api_calls']==0
        assert result['answer'] is None and result['answer_approved'] is False


def test_greeting_with_legal_question_is_not_intercepted():
    q='Bonjour, quel est le contenu de l’article 73 ?'
    def stub(question,on_date,k):
        assert question==q
        return {'api_calls':0,'answer_approved':False,'answer':None,'status':'review_required'}
    assert s.review_query(s.Query(question=q),review=stub)['result']['status']=='review_required'
    assert s.greeting_response('hi article 73') is None
    assert s.greeting_response('hello? article 73') is None


def test_greeting_http(client):
    r=client.post('/api/search',json={'question':'hi'})
    assert r.status_code==200 and r.json()['result']['status']=='greeting'
    assert r.json()['result']['api_calls']==0
