import pytest
from types import SimpleNamespace
from fastapi import HTTPException
from app.qa_service import answer_question

def row(id,country='泰国'):
    return {'id':id,'country':country,'industry':'新能源汽车','title':'市场销量与趋势','summary':'市场销量增长，产车结构变化。','reviewStatus':'待人工复核'}

def output(basis='target_evidence',ids=None):
    return {'assessment':{'conclusion':'建议优先开展市场验证，再决定是否投入建厂。','rationale':'市场增长提供调研理由，但现有资料不含企业成本和渠道报价。','basis':basis,'source_ids':ids if ids is not None else ['TH'],'limitations':['缺少车型细分需求和财务测算。']},'recommendations':[{'text':'先核对目标车型需求和渠道报价','rationale':'补齐进入方式比较所需的企业数据。','source_ids':['TH']}],'direct_answers':[],'analogies':[],'gaps':[]}

def enable(monkeypatch,result):
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-test-key')
    monkeypatch.setattr('app.qa_service.model_json',lambda _:result)

BODY=SimpleNamespace(country='泰国',industry='新能源汽车',question='市场趋势是否值得进入？')

def test_judgment_first_in_answer_and_used_sources_retained(monkeypatch):
    result=output();enable(monkeypatch,result)
    answer=answer_question(BODY,[row('TH')])
    assert answer['answer'].startswith(result['assessment']['conclusion'])
    assert answer['status']=='answered' and answer['assessment']['basis']=='target_evidence'
    assert answer['recommendations']==result['recommendations']
    assert [r['id'] for r in answer['evidence']]==['TH']
    assert answer['unreviewed_source_ids']==['TH']

@pytest.mark.parametrize('change',[{'source_ids':['MISSING']},{'source_ids':['FOREIGN']},{'source_ids':[]},{'basis':'guaranteed'},{'rationale':' '},{'conclusion':'x'*401}])
def test_invalid_judgment_or_foreign_domestic_basis_is_rejected(monkeypatch,change):
    result=output();result['assessment'].update(change);enable(monkeypatch,result)
    with pytest.raises(HTTPException) as err:answer_question(BODY,[row('TH'),row('FOREIGN','越南')])
    assert err.value.detail['code']=='MODEL_EVIDENCE_INVALID'

def test_comparison_only_stays_provisional_and_cannot_reuse_target_id(monkeypatch):
    result=output('comparison_only',['FOREIGN']);result['recommendations']=[];enable(monkeypatch,result)
    answer=answer_question(BODY,[row('FOREIGN','越南')])
    assert answer['status']=='analogy_only' and answer['assessment']['basis']=='comparison_only'
    result['assessment']['source_ids']=['TH']
    with pytest.raises(HTTPException):answer_question(BODY,[row('TH'),row('FOREIGN','越南')])

def test_no_evidence_analysis_has_no_fabricated_citations(monkeypatch):
    result=output('no_evidence',[]);result['general_advice']='仅提供初步调研方法，适用性需要核验。';result['recommendations'][0]['source_ids']=[];enable(monkeypatch,result)
    answer=answer_question(BODY,[])
    assert answer['evidence']==[] and answer['assessment']['basis']=='no_evidence'
    result['recommendations'][0]['source_ids']=['TH']
    with pytest.raises(HTTPException) as err:answer_question(BODY,[])
    assert err.value.detail['code']=='MODEL_RESPONSE_INVALID'

def test_old_responses_are_not_given_a_fabricated_conclusion(monkeypatch):
    enable(monkeypatch,{'direct_answers':[{'text':'只有资料事实','source_ids':['TH']}],'analogies':[],'gaps':[]})
    answer=answer_question(BODY,[row('TH')])
    assert answer['assessment'] is None and answer['recommendations']==[]

def test_prompt_requests_reasoned_decision_without_extra_model_call(monkeypatch):
    calls=[];enable(monkeypatch,output())
    def model(messages):calls.append(messages);return output()
    monkeypatch.setattr('app.qa_service.model_json',model)
    answer_question(BODY,[row('TH')])
    assert len(calls)==1
    assert 'WHY the supplied facts favor that judgment' in calls[0][0]['content']
