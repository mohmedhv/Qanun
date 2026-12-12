"""Local Jurideazor UI. The P4 review adapter never calls a generative model."""
import argparse
from contextlib import contextmanager
from datetime import date
import json
import os
import re
import unicodedata
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
from threading import Lock

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / 'data/db/qanun.db'
STATIC = Path(__file__).resolve().parent / 'static'
REPORT = ROOT / 'eval/p4/week5_grounding_after_ingestion.json'
LOCK = Lock()
app = FastAPI(title='Jurideazor local interface', docs_url=None, redoc_url=None, openapi_url=None)

@app.middleware('http')
async def local_only(request: Request, call_next):
    host = request.headers.get('host', '')
    allowed = host.split(':')[0] in ('127.0.0.1', 'localhost', 'testserver')
    origin = request.headers.get('origin')
    if not allowed or (origin and origin != 'http://' + host):
        return JSONResponse({'detail':'Local origin required.'}, status_code=403)
    response = await call_next(request)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
    return response

class Query(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str = Field(min_length=2, max_length=2000)
    date: str | None = None
    mode: str = 'review'

@contextmanager
def database():
    if not DB.is_file():
        raise HTTPException(503, 'Legal corpus unavailable. Check data/db/qanun.db.')
    con = sqlite3.connect(DB.resolve().as_uri()+'?mode=ro', uri=True)
    con.row_factory = sqlite3.Row
    try:
        yield con
    finally:
        con.close()

def rows(con, sql, params=()):
    return [dict(r) for r in con.execute(sql, params)]

def greeting_response(question):
    """Recognize only complete greetings, never a legal question with a greeting."""
    normalized = unicodedata.normalize('NFKC', question).casefold().strip()
    normalized = re.sub(r'[!?.,…]+$', '', normalized).strip()
    normalized = ' '.join(normalized.split())
    greetings = {'hi', 'hello', 'hey', 'good morning', 'good evening',
                 'good afternoon', 'bonjour', 'bonsoir', 'salut', 'coucou'}
    if normalized not in greetings:
        return None
    return {
        'status': 'greeting', 'api_calls': 0,
        'answer_approved': False, 'answer': None,
        'message': 'Hello! Welcome to Jurideazor, your Algerian labour law research assistant. Ask me a legal question in French, or explore one of the topics below.'
    }


def review_query(data, review=None, research=None):
    q = data.question.strip()
    if len(q)<2 or data.mode not in ('review','research'):
        raise ValueError('Invalid question or mode.')
    if data.date and date.fromisoformat(data.date).isoformat()!=data.date:
        raise ValueError('Use YYYY-MM-DD.')
    if data.mode=='review':
        greeting = greeting_response(q)
        if greeting is not None:
            return {'mode':data.mode,'result':greeting}
        if review is None:
            from src.rag.grounded_review import grounded_review as review
        result = review(q,on_date=data.date or None,k=5)
        if result.get('answer_approved') is not False or result.get('answer') is not None:
            raise RuntimeError('Review adapter must not approve or generate answers.')
    else:
        if research is None:
            from src.search.evidence_search import evidence_search as research
        result = research(q,on_date=data.date or None,k=5)
    if result.get('api_calls') != 0:
        raise RuntimeError('Unexpected API call in local review.')
    return {'mode':data.mode,'result':result}

@app.get('/')
def home(): return FileResponse(STATIC/'index.html')
@app.get('/app.css')
def css(): return FileResponse(STATIC/'app.css',media_type='text/css')
@app.get('/app.js')
def js(): return FileResponse(STATIC/'app.js',media_type='text/javascript')

@app.get('/api/status')
def status():
    with database() as con:
        counts={t:con.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0] for t in ('texts','articles','versions','relations')}
    return {'counts':counts,'mode':'local evidence review','answer_generation':False}

@app.post('/api/search')
def search(data:Query):
    try:
        with LOCK: return review_query(data)
    except ValueError as exc: raise HTTPException(400,'Invalid question or date.') from exc
    except Exception as exc:
        print('Retrieval failed:',type(exc).__name__,flush=True)
        raise HTTPException(503,'Retrieval unavailable. Check corpus, dependencies and E5 cache in the terminal.') from exc

@app.get('/api/library')
def library():
    with database() as con:
        return rows(con,'SELECT text_id,type,number,title,date_signed,jo_number,jo_date,source_url,rank_level,language FROM texts ORDER BY jo_date, text_id')

@app.get('/api/articles')
def articles(text_id:str):
    with database() as con:
        return rows(con,'SELECT article_id,text_id,number,parent_title,parent_chapter FROM articles WHERE text_id=? ORDER BY sort_key,number',(text_id,))

@app.get('/api/article')
def article(text_id:str, number:str, version_id:int|None=None):
    with database() as con:
        base=rows(con,'SELECT * FROM articles WHERE text_id=? AND number=?',(text_id,number))
        versions=rows(con,'SELECT * FROM versions WHERE text_id=? AND article_number=? ORDER BY valid_from,version_number',(text_id,number))
        if not base and not versions: raise HTTPException(404,'Article not found in the corpus.')
        selected=next((v for v in versions if v['version_id']==version_id),None) if version_id is not None else None
        if version_id is not None and selected is None: raise HTTPException(404,'Requested version does not match the article.')
        return {'base':base[0] if base else None,'versions':versions,'selected':selected}

@app.get('/api/relations')
def relations(target:str):
    if not target.strip() or len(target)>200: raise HTTPException(400,'Invalid corpus ID.')
    with database() as con:
        return rows(con,'SELECT source_id,target_id,type FROM relations WHERE source_id=? OR target_id=? ORDER BY type,source_id,target_id',(target,target))

def report_payload(path):
    r=json.loads(path.read_text(encoding='utf-8-sig'))
    return {k:r.get(k) for k in ('run_date','protocol','metric_scope','summary','protected_inputs_unchanged','llm_calls','per_question')}

@app.get('/api/metrics')
def metrics():
    return {'available':REPORT.is_file(),'report':report_payload(REPORT) if REPORT.is_file() else None,'kind':'saved'}

@app.post('/api/evaluate')
def evaluate():
    # Unique output avoids overwriting committed reports; the existing CLI checks protected inputs.
    if not LOCK.acquire(blocking=False): raise HTTPException(409,'Another search or evaluation is running.')
    try:
        with tempfile.TemporaryDirectory(prefix='jurideazor-eval-') as tmp:
            output=Path(tmp)/'report.json'
            completed=subprocess.run([sys.executable,'-m','eval.p4.evaluate_grounding_week5','--output',str(output)],cwd=ROOT,env={**os.environ,'JURIDEAZOR_SEARCH_METHOD':'hybrid'},capture_output=True,timeout=900)
            if completed.returncode or not output.is_file():
                print('Evaluation failed:',completed.returncode,flush=True)
                raise HTTPException(503,'Evaluation failed; check the local evaluation CLI.')
            r=report_payload(output)
            if r['protected_inputs_unchanged'] is not True or r['llm_calls']!=0:
                raise HTTPException(500,'Evaluation protection check failed.')
            return {'available':True,'report':r,'kind':'live'}
    except subprocess.TimeoutExpired as exc: raise HTTPException(504,'Evaluation timed out.') from exc
    finally: LOCK.release()

# Presentation of the existing team pipeline; distinct from P4 evidence approval.
class ChainQuery(BaseModel):
    model_config = ConfigDict(extra='forbid')
    question: str = Field(min_length=2, max_length=2000)
    date: str | None = None
    allow_provider: bool = False

@app.get('/api/demo/cases')
def demo_cases():
    from .demo import CASES, saved_demo
    return [{'id':case, 'question':saved_demo(ROOT,case)['question']} for case in CASES]

@app.get('/api/demo/case')
def demo_case(case:str):
    from .demo import saved_demo
    try:
        return saved_demo(ROOT,case)
    except ValueError as exc:
        raise HTTPException(404,'Unknown saved case.') from exc

@app.get('/api/demo/comparison')
def demo_comparison():
    from .demo import comparison
    return comparison(ROOT)

@app.get('/api/demo/version')
def demo_version(version_id:int,number:str):
    with database() as con:
        found=rows(con,'SELECT version_id,text_id,article_number FROM versions WHERE version_id=? AND article_number=?',(version_id,number))
    if len(found)!=1: raise HTTPException(404,'Recorded version unavailable or changed.')
    return found[0]

@app.get('/api/demo/settings')
def demo_settings():
    return {'provider_enabled':os.getenv('JURIDEAZOR_ALLOW_LIVE_MODEL')=='1'}

@app.post('/api/demo/chain')
def demo_chain(data:ChainQuery):
    from .demo import MODEL, public_chain
    from src.rag.chain import run_chain
    from src.common.config import load_config
    if not data.question.strip() or (data.date and not re.fullmatch(r'\d{4}-\d{2}-\d{2}',data.date)):
        raise HTTPException(400,'Invalid question or date.')
    try:
        if data.date: date.fromisoformat(data.date)
    except ValueError as exc: raise HTTPException(400,'Invalid date.') from exc
    if data.allow_provider and os.getenv('JURIDEAZOR_ALLOW_LIVE_MODEL')!='1':
        raise HTTPException(403,'Live provider calls are disabled on the server.')
    try:
        with LOCK:
            # No API key in cache-only configuration; even a cache-miss race cannot send a request.
            config=load_config() if data.allow_provider else {'llm':{'model':MODEL},'paths':{'cache':'cache/llm'}}
            if config['llm']['model']!=MODEL:
                raise ValueError('Configured model differs from the team model.')
            result=run_chain(data.question.strip(),date=data.date,run=data.allow_provider,config=config)
            return public_chain(result,'live team chain (provider permitted)' if data.allow_provider else 'live team chain (cache-only / dry run)')
    except Exception as exc:
        print('Team chain failed:',type(exc).__name__,flush=True)
        raise HTTPException(503,'Team chain unavailable. Check local configuration, model cache and terminal.') from exc


def main():
    import uvicorn
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port',type=int,default=8765)
    args=parser.parse_args()
    os.chdir(ROOT)
    os.environ.setdefault('JURIDEAZOR_SEARCH_METHOD','hybrid')
    uvicorn.run(app,host='127.0.0.1',port=args.port,access_log=False)

if __name__=='__main__': main()
