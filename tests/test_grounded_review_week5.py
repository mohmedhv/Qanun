"""Offline adapter tests: no real corpus or model calls."""
import pytest
from src.rag.grounded_review import resolve_review_date, grounded_review
from test_evidence_verifier_week5 import corpus, candidate as sqlite_candidate

DAY = '2004-02-29'

@pytest.mark.parametrize('q,day', [('Au 29 février 2004 ?', DAY), ('Le 1er août 2000 ?', '2000-08-01'),
    ('Au 2001-03-04 ?', '2001-03-04'), ('Le 15 JUIN 1998 ?', '1998-06-15')])
def test_point_date(q, day):
    assert resolve_review_date(q)['on_date'] == day

@pytest.mark.parametrize('q,supplied,reason', [
    ('Le 29 février 2003 ?', None, 'invalid_calendar_date'),
    ('Le 31 avril 2000 ?', None, 'invalid_calendar_date'),
    ('Au 2000-13-01 ?', None, 'invalid_calendar_date'),
    ('Le 1 janvier 2000 ?', '2000-01-02', 'conflicting_explicit_dates'),
    ('Entre le 1 janvier 2000 et le 2 janvier 2000 ?', None, 'multiple_dates_or_interval'),
    ('Depuis le 1 janvier 2000 ?', None, 'multiple_dates_or_interval'),
    ('En 2001, au 2000-01-01 ?', None, 'conflicting_year_context'),
    ('Question ?', 'bad', 'invalid_calendar_date')])
def test_bad_date_stops_before_route(q, supplied, reason):
    def forbidden(*a, **kw):
        pytest.fail('routing must not be called')
    out = grounded_review(q, supplied, route_fn=forbidden)
    assert out['reason'] == reason and out['prompt_preview'] is None
    assert out['api_calls'] == 0 and not out['answer_approved']


def test_legacy_year_convention_preserved():
    r = resolve_review_date('En 1995 ?')
    assert r['on_date'] is None and r['reason'] == 'legacy_router_date_convention'


def candidate(number='3', text_id='fixture-a'):
    cid = f'{text_id}-art-{number}'
    return dict(cite_id=cid, article_id=cid, text_id=text_id, number=number, version_id=1,
                text='Formation professionnelle.', valid_from='2000-01-01', valid_to=None,
                version_status='in_force')


def route(*cs, status='ready_for_p5_review'):
    def f(question, on_date, k):
        assert on_date == DAY
        return dict(as_of=on_date, routing={'route':'dated'}, retrieval={'candidates':list(cs), 'trace':[]},
                    grounding=dict(status=status, reason='fixture', handoff_candidates=list(cs),
                                   handoff_cite_ids=[c['cite_id'] for c in cs]))
    return f


def verified(c, day):
    return dict(status='source_backed', eligible_for_grounding=True, cite_id=c['cite_id'],
                version_id=c['version_id'], as_of=day,
                citations=[dict(text_id=c['text_id'], provision='Art. '+c['number'], source_url='https://example.invalid/fixture')])


def test_prompt_review_only_and_trace():
    c = candidate()
    out = grounded_review('Formation le 29 février 2004 ?', route_fn=route(c), verify_fn=verified)
    assert out['status'] == 'ready_for_p5_review'
    assert c['text'] in out['prompt_preview'] and DAY in out['prompt_preview']
    assert c['cite_id'] in out['prompt_preview'] and 'https://example.invalid/fixture' in out['prompt_preview']
    assert out['lexical_diagnostics'][0]['shared_tokens'] == ['formation']
    assert out['answer'] is None and not out['answer_approved'] and not out['relevance_verified']
    assert out['api_calls'] == 0

@pytest.mark.parametrize('status',['abstain','review_required','out_of_scope','temporal_fact_only','delegate_to_p5_rules'])
def test_non_ready_never_builds_prompt(status):
    def forbidden(*a, **kw):
        pytest.fail('no verification for non-ready route')
    out = grounded_review('Question ?', DAY, route_fn=route(status=status), verify_fn=forbidden)
    assert out['status'] == status and out['prompt_preview'] is None

@pytest.mark.parametrize('override',[{'status':'provisional'},{'as_of':'2001-01-01'}, {'version_id':7},
    {'cite_id':'fake'}, {'citations':[]}, {'eligible_for_grounding':False}])
def test_reverification_fails_closed(override):
    out = grounded_review('Question ?', DAY, route_fn=route(candidate()),
                          verify_fn=lambda c,d: dict(verified(c,d), **override))
    assert out['reason'] == 'handoff_reverification_failed' and out['prompt_preview'] is None


def test_duplicate_bare_numbers_across_laws_block_preview():
    out = grounded_review('Question ?', DAY, route_fn=route(candidate(),candidate(text_id='fixture-b')), verify_fn=verified)
    assert out['reason'] == 'ambiguous_bare_article_numbers' and out['prompt_preview'] is None


def test_graph_only_candidate_blocked():
    out = grounded_review('Question ?', DAY, route_fn=route(dict(candidate(), graph_expanded=True)), verify_fn=verified)
    assert out['reason'] == 'handoff_reverification_failed'


def test_numeric_date_not_silently_treated_as_today():
    assert resolve_review_date('Au 15/06/1998 ?')['reason'] == 'unsupported_numeric_date_format'

def test_resolved_date_must_be_preserved():
    out = grounded_review('Question ?', DAY, route_fn=lambda *a, **kw: {'as_of':'2004-03-01'})
    assert out['reason'] == 'resolved_date_not_preserved' and out['prompt_preview'] is None

def test_real_sqlite_verifier_at_prompt_boundary(corpus):
    c = sqlite_candidate(corpus, 1)
    out = grounded_review('Formation le 29 février 2004 ?', route_fn=route(c))
    assert out['prompt_preview'] and out['evidence'][0]['version_id'] == 1
    assert not out['answer_approved']
    c['text'] = 'Invented.'
    bad = grounded_review('Formation le 29 février 2004 ?', route_fn=route(c))
    assert bad['reason'] == 'handoff_reverification_failed' and bad['prompt_preview'] is None
