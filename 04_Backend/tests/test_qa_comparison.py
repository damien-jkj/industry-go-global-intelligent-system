from types import SimpleNamespace
import json,httpx,pytest
from fastapi import HTTPException
from app.qa_service import answer_question,retrieve

def row(id,country,review=True):
    return {'id':id,'country':country,'industry':'新能源汽车','title':'tariff customs','summary':'tariff guidance','scope':'general','reviewStatus':'已人工复核' if review else '待人工复核'}

def enable(monkeypatch,output):
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-key')
    def respond(*args,**kwargs):
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),json={'choices':[{'message':{'content':json.dumps(output)}}]})
    monkeypatch.setattr('app.qa_service.httpx.post',respond)

def test_no_evidence_calls_model_as_uncited_general_analysis(monkeypatch):
    enable(monkeypatch,{'general_advice':'General investigation steps','gaps':['Need local policy evidence']})
    body=SimpleNamespace(country='A',industry='新能源汽车',question='astrophysics')
    result=answer_question(body,[])
    assert result['model_used'] is True and result['status']=='general_analysis'
    assert result['evidence']==[] and result['direct_answers']==[] and result['analogies']==[]
    assert result['general_advice']=='General investigation steps'
    assert not retrieve('astrophysics','A','新能源汽车',[row('x','A')])[0]


def test_partial_answer_and_cross_country_suggestions(monkeypatch):
    body=SimpleNamespace(country='A',industry='新能源汽车',question='tariff')
    enable(monkeypatch,{'direct_answers':[{'text':'Target evidence [a]','source_ids':['a']}],'analogies':[{'text':'Compare procedures only [b]','source_ids':['b']}],'gaps':['Specific tax rate unknown']})
    result=answer_question(body,[row('a','A'),row('b','B')])
    assert result['status']=='answered' and len(result['evidence'])==2
    enable(monkeypatch,{'direct_answers':[],'analogies':[{'text':'Comparison only [b]','source_ids':['b']}],'gaps':['No target evidence']})
    assert answer_question(body,[row('b','B')])['status']=='analogy_only'

def test_foreign_reference_cannot_be_domestic_fact(monkeypatch):
    enable(monkeypatch,{'direct_answers':[{'text':'Wrong legal transfer','source_ids':['b']}],'analogies':[],'gaps':[]})
    with pytest.raises(HTTPException) as err:answer_question(SimpleNamespace(country='A',industry='新能源汽车',question='tariff'),[row('b','B')])
    assert err.value.status_code==502

def test_pending_review_records_can_trigger_model_without_changing_status(monkeypatch):
    enable(monkeypatch,{'direct_answers':[{'text':'Provisional answer [pending]','source_ids':['pending']}],'analogies':[],'gaps':['Pending human review']})
    pending=row('pending','A',False)
    result=answer_question(SimpleNamespace(country='A',industry='新能源汽车',question='tariff'),[pending])
    assert result['model_used'] is True
    assert result['unreviewed_source_ids']==['pending']
    assert result['evidence'][0]['reviewStatus']==pending['reviewStatus']
    direct,_=retrieve('tariff','A','新能源汽车',[row('a-pending','A',False),row('z-reviewed','A')])
    assert direct[0]['id']=='z-reviewed'
