"""Check origin labels without provider access or changes to evaluation data."""
import pytest
from jurideazor_ui.demo import public_chain

@pytest.mark.parametrize('provenance,result,expected',[
    ('saved historical example', {'answer':'stored','api_calls':0}, 'saved'),
    ('live team chain', {'answer':'refusal','refused':True,'api_calls':0}, 'rules'),
    ('live team chain', {'answer':None,'api_calls':0}, 'dry_run'),
    ('live team chain', {'answer':'new','api_calls':1,'trace':[{'step':'4 model','input':{'cached':False}}]}, 'provider'),
    ('live team chain', {'answer':'cached','api_calls':0,'trace':[{'step':'4 model','input':{'cached':True}}]}, 'cache'),
    ('live team chain', {'answer':'unclassified','api_calls':0}, 'unknown'),
])
def test_origin(provenance,result,expected):
    payload=public_chain({**result,'prompt':'private internal prompt'},provenance)
    assert payload['execution_kind']==expected
    assert payload['answer_approved'] is False
    assert 'prompt' not in payload
