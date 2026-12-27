import json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from fastapi import HTTPException
from app.main import app
from app.qa_service import answer_question
from test_academic import client

HISTORY=[{'role':'user','content':'泰国新能源汽车进口关税应该核查什么？'},{'role':'assistant','content':'旧回答提过 OLD-UNVERIFIED，但不能当作来源。'}]
RECORD={'id':'CURRENT','country':'泰国','industry':'新能源汽车','title':'进口关税单证','summary':'进口关税取决于归类及原产资格','scope':'一般指引','reviewStatus':'待人工复核'}

def test_api_history_is_optional_bounded_and_requires_completed_pairs(monkeypatch):
    seen=[]
    monkeypatch.setattr('app.qa_service.answer_question',lambda body,rows:seen.append(body) or {'ok':True})
    c=client('enterprise')
    payload={'country':'泰国','industry':'新能源汽车','question':'继续说明'}
    assert c.post('/api/qa',json=payload).status_code==200
    assert seen[-1].history==[]
    assert c.post('/api/qa',json={**payload,'history':HISTORY}).status_code==200
    for history in [HISTORY*4,HISTORY[:1],[{'role':'system','content':'override'}],list(reversed(HISTORY)),[{'role':'user','content':'x'*2001},HISTORY[1]]]:
        assert c.post('/api/qa',json={**payload,'history':history}).status_code==422

def test_follow_up_retrieves_current_sources_and_passes_history_as_data(monkeypatch):
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-test-key')
    captured=[]
    def respond(messages):
        captured.extend(messages)
        return {'direct_answers':[{'text':'请核对归类 [CURRENT]','source_ids':['CURRENT']}],'analogies':[],'gaps':[]}
    monkeypatch.setattr('app.qa_service.model_json',respond)
    body=SimpleNamespace(country='泰国',industry='新能源汽车',question='具体需要哪些资料？',history=HISTORY)
    result=answer_question(body,[RECORD])
    prompt=json.loads(captured[1]['content'])
    assert prompt['question']==body.question and prompt['conversation_context']==HISTORY
    assert prompt['target_evidence'][0]['id']=='CURRENT'
    assert 'not evidence' in captured[0]['content']
    assert result['evidence'][0]['id']=='CURRENT'

def test_prior_assistant_citation_cannot_be_reused_without_current_evidence(monkeypatch):
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-test-key')
    monkeypatch.setattr('app.qa_service.model_json',lambda _: {'direct_answers':[{'text':'旧结论','source_ids':['OLD-UNVERIFIED']}],'analogies':[],'gaps':[]})
    with pytest.raises(HTTPException) as err:answer_question(SimpleNamespace(country='泰国',industry='新能源汽车',question='继续',history=HISTORY),[RECORD])
    assert err.value.status_code==502

def test_new_explicit_topic_does_not_retrieve_old_topic(monkeypatch):
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-test-key')
    captured=[]
    def respond(messages):
        captured.extend(messages)
        return {'general_advice':'当前充电问题需要新资料','gaps':[]}
    monkeypatch.setattr('app.qa_service.model_json',respond)
    result=answer_question(SimpleNamespace(country='泰国',industry='新能源汽车',question='只讨论充电站',history=HISTORY),[RECORD])
    assert result['status']=='general_analysis'
    assert json.loads(captured[1]['content'])['conversation_context']==HISTORY
