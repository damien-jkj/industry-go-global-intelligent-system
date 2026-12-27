from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from app.qa_service import answer_question
from test_qa_comparison import enable,row


def output(tips):return {'direct_answers':[],'analogies':[],'gaps':[],'tips':tips}
def tip(kind='evidence',ids=None):return {'category':'关税税费','kind':kind,'text':'核对引用中的商品范围与适用日期。','source_ids':['a'] if ids is None else ids}
def question():return SimpleNamespace(country='A',industry='新能源汽车',question='tariff customs')


def test_generated_tip_references_are_preserved_even_if_not_in_main_answer(monkeypatch):
    enable(monkeypatch,output([tip()]))
    result=answer_question(question(),[row('a','A',False)])
    assert result['tips'][0]['kind']=='evidence'
    assert [r['id'] for r in result['evidence']]==['a']
    assert result['unreviewed_source_ids']==['a']


def test_foreign_source_cannot_become_target_country_tip(monkeypatch):
    enable(monkeypatch,output([tip(ids=['foreign'])]))
    with pytest.raises(HTTPException) as exc:answer_question(question(),[row('a','A'),row('foreign','B')])
    assert exc.value.detail['code']=='MODEL_EVIDENCE_INVALID'


def test_checklist_tip_does_not_claim_source_evidence(monkeypatch):
    enable(monkeypatch,output([tip(kind='checklist',ids=[])]))
    result=answer_question(question(),[row('a','A')])
    assert result['tips'][0]['kind']=='checklist' and result['evidence']==[]
    enable(monkeypatch,output([tip(kind='checklist')]))
    with pytest.raises(HTTPException):answer_question(question(),[row('a','A')])


def test_no_retrieved_evidence_only_allows_investigation_tips(monkeypatch):
    enable(monkeypatch,{'general_advice':'Investigate product classification','gaps':['Missing evidence'],'tips':[tip(kind='checklist',ids=[])]})
    result=answer_question(question(),[])
    assert result['tips'][0]['source_ids']==[] and result['status']=='general_analysis'
    enable(monkeypatch,{'general_advice':'Unknown','gaps':[],'tips':[tip()]})
    with pytest.raises(HTTPException):answer_question(question(),[])


@pytest.mark.parametrize('changes',[{'kind':'verified'},{'category':'随意类别'},{'text':''},{'text':'x'*401},{'source_ids':[]}])
def test_invalid_generated_tip_is_rejected(monkeypatch,changes):
    enable(monkeypatch,output([{**tip(),**changes}]))
    with pytest.raises(HTTPException):answer_question(question(),[row('a','A')])
