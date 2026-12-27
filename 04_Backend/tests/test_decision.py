import copy,json
from types import SimpleNamespace
import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.decision_service import build_scan,trends
from app.store import read_sources
from test_academic import client


def test_scan_is_authenticated_and_validates_scope():
    c=TestClient(app)
    assert c.post('/api/decision/scan',json={'countries':['泰国'],'industry':'新能源汽车'}).status_code==401
    c=client('enterprise')
    for body in [{'countries':[],'industry':'新能源汽车'},{'countries':['不存在'],'industry':'新能源汽车'},{'countries':['泰国'],'industry':'任意行业'}]:
        assert c.post('/api/decision/scan',json=body).status_code==422


def test_real_seed_scan_has_sources_not_fabricated_gap(monkeypatch):
    def forbidden(*a,**kw):raise AssertionError('scan must not call model')
    monkeypatch.setattr('httpx.post',forbidden)
    data=client('enterprise').post('/api/decision/scan',json={'countries':['泰国','越南','泰国'],'industry':'新能源汽车'}).json()
    assert data['countries']==['泰国','越南']
    thai=data['markets'][0]
    assert any(m['metric']=='电动乘用车销量' and m['value']==14 and m['unit']=='万辆' and m['period']=='2025' for m in thai['capacity'])
    assert any(m['value']==57289 and m['period']=='2025-H1' for m in thai['capacity'])
    assert thai['gaps']==[] and thai['status']['gap']=='missing'
    assert thai['shares'] and thai['status']['structure']=='partial'
    assert all(m['source_id'] in data['sources'] for m in thai['capacity']+thai['shares'])
    assert any(a['dimension']=='gap' for a in data['actions'])
    assert not any('score' in m for m in data['markets'])


def test_capacity_growth_respects_basis_and_forecast_year():
    rows=[source([metric(100),metric(124,'2025')])]
    result=build_scan(['泰国'],'新能源汽车',rows)
    assert result['markets'][0]['trends'][0]['change_pct']==24
    assert result['markets'][0]['trends'][0]['annual']
    rows=[source([metric(100),metric(124,'2025',basis='预测值')])]
    assert build_scan(['泰国'],'新能源汽车',rows)['markets'][0]['trends']==[]


def test_review_filter_does_not_turn_empty_evidence_into_zero_market():
    data=client().post('/api/decision/scan',json={'countries':['泰国'],'industry':'新能源汽车','include_pending':False}).json()
    market=data['markets'][0]
    assert market['source_count']==0 and market['capacity']==[] and market['status']['capacity']=='missing'
    assert data['sources']=={}


def metric(value=100,period='2024',**kw):
    return {'metric':'销量','period':period,'value':value,'unit':'辆','basis':'统计值','role':'capacity','source_id':'one',**kw}


def test_trend_does_not_join_definitions_sources_or_zero_baseline():
    assert trends([metric(0),metric(50,'2025')])==[]
    assert trends([metric(),metric(50,'2025',source_id='two')])==[]
    assert trends([metric(),metric(50,'2025',unit='万辆')])==[]
    assert trends([metric(),metric(50,'2025',basis='预测值')])==[]
    r=trends([metric(),metric(120,'2026')])[0]
    assert r['change_pct']==20 and not r['annual']


def source(observations,**kw):
    return {'id':'one','country':'泰国','industry':'新能源汽车','title':'电池与充电研究','summary':'需求缺口有待验证','reviewStatus':'已人工复核','observations':observations,**kw}


def pair():
    common={'metric':'年度需求／可用供给','period':'2025','unit':'辆','basis':'统计值','comparison_key':'compact-ev-2025','product':'紧凑纯电车','geography':'泰国','coverage':'全国年度可交易量','quantity_basis':'available_quantity'}
    return [{**common,'role':'demand','value':100},{**common,'role':'supply','value':80}]


def test_gap_requires_explicit_compatible_available_quantities():
    values=pair();result=build_scan(['泰国'],'新能源汽车',[source(values)])
    assert result['markets'][0]['gaps'][0]['difference']==20
    assert result['markets'][0]['status']['gap']=='available'
    assert result['markets'][0]['signals']
    for field,value in [('unit','万辆'),('period','2024'),('coverage','不同车型'),('quantity_basis','production_capacity'),('product','其他车型')]:
        changed=copy.deepcopy(values);changed[1][field]=value
        assert not build_scan(['泰国'],'新能源汽车',[source(changed)])['markets'][0]['gaps']
    assert not build_scan(['泰国'],'新能源汽车',[source(values+[values[1]])])['markets'][0]['gaps']


def test_general_or_regional_context_cannot_supply_product_market_totals():
    rows=[source([metric()],industry='综合市场'),source([metric()],id='region',country='区域研究',applicableCountries=['泰国'])]
    r=build_scan(['泰国'],'新能源汽车',rows)
    assert r['markets'][0]['capacity']==[] and r['markets'][0]['source_count']==0
    assert set(r['markets'][0]['context_source_ids'])=={'region'}


def test_scenario_is_explicit_assumption_and_requires_matching_scope():
    c=client('enterprise');body={'country':'泰国','product':'电动车','period':'2027 假设','geography':'泰国全国','coverage':'同价格段','unit':'辆','demand':100,'supply':80,'same_basis':True}
    data=c.post('/api/decision/scenario',json=body).json()
    assert data['type']=='user_assumption' and data['difference']==20 and data['ratio_pct']==20
    assert data['source_ids']==[]
    assert c.post('/api/decision/scenario',json={**body,'demand':0,'supply':0}).json()['ratio_pct'] is None
    for changes in [{'same_basis':False},{'supply':-1},{'coverage':' '},{'demand':'NaN'}]:
        assert c.post('/api/decision/scenario',json={**body,**changes}).status_code==422


def test_ai_uses_scan_evidence_and_respects_review_filter(monkeypatch):
    calls=[]
    def fake(body,rows, *, require_target_evidence):
        assert require_target_evidence
        calls.append(rows)
        return {'evidence':rows[:1],'direct_answers':[],'analogies':[],'gaps':[],'model_used':True}
    monkeypatch.setattr('app.qa_service.answer_question',fake)
    c=client('enterprise')
    result=c.post('/api/decision/analyze',json={'country':'泰国','industry':'新能源汽车','include_pending':False})
    assert result.status_code==200 and calls==[[]]
    result=c.post('/api/decision/analyze',json={'country':'泰国','industry':'新能源汽车'})
    assert result.status_code==200 and calls[-1]
    assert all(r['country']=='泰国' or '泰国' in r.get('applicableCountries',[]) for r in calls[-1])
    assert result.json()['source_versions']


@pytest.mark.parametrize('mode,code', [
    ('explore', 'NO_SCAN_EVIDENCE'),
    ('standard', 'NO_STANDARD_EVIDENCE'),
    ('strict', 'NO_REVIEWED_EVIDENCE'),
])
def test_analysis_needs_direct_retrieval(monkeypatch, mode, code):
    monkeypatch.setenv('LLM_ENABLED', '1')
    monkeypatch.setenv('DEEPSEEK_API_KEY', 'test-only')
    monkeypatch.setattr('app.qa_service.model_json', lambda *_: pytest.fail('no model expected'))
    c = client('enterprise')
    for comparison in ([], [{'id': 'comparison-only'}]):
        monkeypatch.setattr('app.qa_service.retrieve', lambda *_: ([], comparison))
        response = c.post('/api/decision/analyze', json={
            'country': '泰国', 'industry': '新能源汽车', 'review_mode': mode})
        assert response.status_code == 422
        assert response.json()['detail']['code'] == code


@pytest.mark.parametrize("assisted", [False, True])
def test_analysis_validates_actual_retrieval_and_versions(monkeypatch, assisted):
    c = client('enterprise')
    body = {'country': '泰国', 'industry': '新能源汽车', 'review_mode': 'explore'}
    monkeypatch.setenv('LLM_ENABLED', '1')
    monkeypatch.setenv('DEEPSEEK_API_KEY', 'test-only')
    if assisted:
        body["strategy"]="assisted"
        from app.qa_tools import focus_evidence
        def with_external_offer(*args):
            records=focus_evidence(*args)
            return [dict(records[0], id="external-offer"), *records]
        monkeypatch.setattr("app.qa_tools.focus_evidence",with_external_offer)
        monkeypatch.setenv("QA_DEEPSEEK_API_KEY", "test-only")
        monkeypatch.setenv("LLM_ENABLED", "0")
    captured = []

    def model(messages, *, chat_only=False):
        assert chat_only == assisted
        payload = json.loads(messages[-1]['content'])
        records = payload['target_evidence']
        assert records and all(r['country'] == '泰国' for r in records)
        assert all(r['id']!='external-offer' for r in records)
        captured.append(records[0]['id'])
        sid = captured[0] if len(captured) == 1 else 'outside-retrieval'
        return {'direct_answers': [{'text': '依据示例', 'source_ids': [sid]}],
                'analogies': [], 'gaps': []}

    monkeypatch.setattr('app.qa_service.model_json', model)
    data = c.post('/api/decision/analyze', json=body).raise_for_status().json()
    assert data['analysis']['model_used']
    assert data['source_versions'] == {captured[0]: data['analysis']['evidence'][0].get('version', 1)}
    invalid = c.post('/api/decision/analyze', json=body)
    assert invalid.status_code == 502
    assert invalid.json()['detail']['code'] == 'MODEL_EVIDENCE_INVALID'
