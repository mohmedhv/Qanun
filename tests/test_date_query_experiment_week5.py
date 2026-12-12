import pytest
from eval.p4.compare_date_query_week5 import retrieval_query, compare, load_development

DAY='2004-02-29'

@pytest.mark.parametrize('q,expected', [
    ('Quelle formation le 29 février 2004 ?', 'Quelle formation?'),
    ('Quelle formation au 2004-02-29 ?', 'Quelle formation?'),
    ('Article 15 de la loi 90-11 le 2004-02-29 ?', 'Article 15 de la loi 90-11?'),
    ('Quel délai de 30 jours le 2004-02-29 ?', 'Quel délai de 30 jours?'),
])
def test_only_trailing_date_removed(q,expected):
    assert retrieval_query(q,DAY)==(expected,'trailing_point_date_removed')

@pytest.mark.parametrize('q', [
    'Depuis le 29 février 2004 ?', 'Avant le 29 février 2004 ?',
    'Question le 29 février 2003 ?', 'Question le 2004-02-28 ?',
    'Question le 29/02/2004 ?', 'Question en 2004 ?',
    'Le 29 février 2004 ?', 'Comparer la France au 2004-02-29 ?',
    'Question « le 2004-02-29 » ?', 'Date de départ le 2004-02-29 ?',
    'Le 2004-02-29, quelle formation ?',
])
def test_unsupported_or_ambiguous_preserved(q):
    assert retrieval_query(q,DAY)[0]==q


def test_paired_retrieval_preserves_original_routing_and_date():
    q='Quelle formation le 29 février 2004 ?'
    calls=[]
    def evidence(query,on_date,k):
        assert on_date==DAY and k==5
        calls.append(query)
        cid='fixture-art-2' if len(calls)==1 else 'fixture-art-3'
        return dict(trace=[dict(cite_id=cid,signals={'method':'hybrid'},verification={'status':'source_backed','eligible_for_grounding':True})])
    def route(question,on_date,k,evidence_fn):
        assert question==q and on_date==DAY
        found=evidence_fn(question,on_date,k)
        return dict(as_of=DAY,api_calls=0,answer_approved=False,retrieval=found,
                    grounding=dict(status='review_required',reason='fixture',handoff_cite_ids=[],answer_approved=False))
    out=compare(q,DAY,['fixture-art-3'],evidence_fn=evidence,route_fn=route)
    assert calls==[q,'Quelle formation?']
    assert out['ranking_changed'] and not out['handoff_changed']
    assert out['original']['matching_rank'] is None and out['variant']['matching_rank']==1


def test_early_refusal_never_calls_retrieval():
    out=compare('Quel droit en France le 2004-02-29 ?',DAY,evidence_fn=lambda *a,**kw:pytest.fail('no search'))
    assert out['original']['status']==out['variant']['status']=='out_of_scope'
    assert not out['handoff_changed']


def test_conflicting_date_not_compared():
    with pytest.raises(ValueError): compare('Question le 2004-02-28 ?',DAY)


def test_development_only(tmp_path):
    p=tmp_path/'questions.csv'
    p.write_text('question_id,split,question,expected_cite_id\n'+''.join(f'Q{i},dev,Question,fixture-art-2\n' for i in range(10))+'Q11,test,Question,NONE\n',encoding='utf-8')
    assert len(load_development(p))==10
    p.write_text(p.read_text().replace('Q0,dev','IQ01,dev'),encoding='utf-8')
    with pytest.raises(ValueError): load_development(p)
