import json
import pytest
from fastapi import HTTPException
from app import qa_service
from test_auth_versions import session
from test_live_reports import base


@pytest.fixture
def model(monkeypatch):
    monkeypatch.setenv('LLM_ENABLED', '1')
    monkeypatch.setenv('DEEPSEEK_API_KEY', 'offline-test')
    calls = []

    def fake(messages):
        payload = json.loads(messages[-1]['content'])
        calls.append(payload)
        result = {name: dict(text='建议核实渠道库存。', refs=[ids[0]])
                  for name,ids in payload['sections'].items()}
        if 'business_fit' in result:
            note = payload['enterprise']['business_note']
            result['business_fit'].update(anchor=note[:20],text=(
                '先确认维修网点覆盖后再试销。' if '售后' in note else '先核实车队采购周期。'))
        if 'negotiation' in result:
            result['negotiation']['text']='先复核运费覆盖范围。'
        return result

    monkeypatch.setattr(qa_service, 'model_json', fake)
    return calls


def create(client, **kw):
    report = client.post('/api/reports', json=dict(base, **kw)).raise_for_status().json()
    return f"/api/reports/{report['series']}/{report['version']}", report


def test_consent_version_cache_and_scope(model, monkeypatch):
    c = session('enterprise')
    params = dict(review_mode='explore', import_month='2027-10', business_note='曼谷售后',
                  price_basis='内部条件', buyer_ceiling=490000, seller_floor=510000)
    path, original = create(c, **params)
    url = path+'/analysis'
    assert c.get(url).json()['state']=='available'
    for body in ({}, {'confirmed':False}, {'confirmed':1}, {'confirmed':True, 'sources':[]}):
        assert c.post(url,json=body).status_code==422
    other = session('analyst')
    assert other.post(url,json={'confirmed':True}).status_code==404
    assert not model
    result = c.post(url,json={'confirmed':True}).raise_for_status().json()
    assert result['state']=='ready' and result['analysis']['shared']==[]
    assert 'policy' in result['analysis']['sections']
    assert model[0]['enterprise']=={}
    assert not any(x in str(model[0]) for x in ('曼谷售后','内部条件','490000','历史税率','RD-VAT-807'))
    assert all(k.startswith('P') for k in model[0]['sections']['policy'])
    assert c.post(url,json={'confirmed':True,'include_prices':True}).json()==result
    assert c.get(path).json()==original and other.get(url).status_code==404
    assert len(model)==1
    path2,_ = create(c,**params,series=original['series'],base_version=1)
    r = c.post(path2+'/analysis',json={'confirmed':True,'include_prices':True}).json()
    assert r['analysis']['version']==2 and len(model)==2
    assert list(model[1]['enterprise'])==['pricing']
    assert model[1]['enterprise']['pricing']['gap']==-20000
    monkeypatch.setenv('LLM_ENABLED','0')
    assert c.get(url).json()==result


def test_no_fallback_or_accidental_request(model,monkeypatch):
    c = session('enterprise')
    path,_ = create(c,review_mode='strict')
    assert c.post(path+'/analysis',json={'confirmed':True}).json()['detail']['code']=='NO_REPORT_EVIDENCE'
    monkeypatch.setenv('LLM_ENABLED','0')
    path,_ = create(c)
    assert c.get(path+'/analysis').json()['state']=='disabled'
    assert c.post(path+'/analysis',json={'confirmed':True}).status_code==503
    assert not model


@pytest.mark.parametrize('failure',['timeout','scope','number','wrong_section','malformed'])
def test_invalid_or_timeout_releases_claim(model,monkeypatch,failure):
    c = session('enterprise')
    path,original = create(c,review_mode='explore',import_month='2027-01',business_note='售后')
    url = path+'/analysis'
    post = lambda: c.post(url,json={'confirmed':True,'include_note':True})
    fake = qa_service.model_json

    def bad(messages):
        assert post().json()=={'state':'pending'}
        if failure=='timeout':
            raise HTTPException(504, detail={'code':'MODEL_TIMEOUT'})
        output = fake(messages)
        if failure=='malformed':
            return []
        if failure=='number':
            output['summary']['text']='销量为 999 辆。'
        else:
            output['policy']['refs']=['M1' if failure=='wrong_section' else 'P999']
        return output

    monkeypatch.setattr(qa_service,'model_json',bad)
    assert post().status_code==(504 if failure=='timeout' else 502)
    assert c.get(url).json()['state']=='available' and c.get(path).json()==original
    monkeypatch.setattr(qa_service,'model_json',fake)
    assert post().json()['state']=='ready'
    assert model[-1]['enterprise']=={'business_note':'售后'}


def test_changed_business_constraints_are_opt_in_each_version(model):
    c = session('enterprise')
    path, first = create(c,business_note='车队采购，内部代号甲',buyer_ceiling=1234567)
    ask = lambda path, **kw: c.post(path+'/analysis',json=dict(confirmed=True,**kw)).raise_for_status().json()
    original = ask(path,include_note=True)
    params = dict(series=first['series'],base_version=1,business_note='尚无当地售后伙伴')
    second_path, second = create(c,**params)
    new = ask(second_path,include_note=True)
    assert model[-1]['changed_inputs']==['business_note']
    assert '内部代号甲' not in str(model[-1]) and '1234567' not in str(model[-1])
    assert first['metrics']==second['metrics'] and first['screening']==second['screening']
    assert '车队' in original['analysis']['sections']['business_fit']['text']
    assert '维修' in new['analysis']['sections']['business_fit']['text']
    assert 'anchor' not in str(new)
    assert c.get(path+'/analysis').json()==original
    third_path,_ = create(c,series=first['series'],base_version=2,business_note='转为零售',seller_floor=111111)
    third = ask(third_path)
    assert model[-1]['changed_inputs']==[] and not model[-1]['enterprise']
    assert 'business_fit' not in third['analysis']['sections']
    assert 'negotiation' not in third['analysis']['sections']
    assert '转为零售' not in str(model[-1]) and '尚无当地售后伙伴' not in str(model[-1])


@pytest.mark.parametrize('bad',['unrelated','repeat'])
def test_reject_unrelated_or_repeated_business_fit(model,monkeypatch,bad):
    c = session('enterprise')
    path,_ = create(c,business_note='仅供车队')
    fake = qa_service.model_json
    def wrong(messages):
        response = fake(messages)
        if bad=='unrelated':
            response['business_fit']['anchor']='海外经销商'
        else:
            response['business_fit']['text']=response['summary']['text']
        return response
    monkeypatch.setattr(qa_service,'model_json',wrong)
    assert c.post(path+'/analysis',json={'confirmed':True,'include_note':True}).status_code==502
    assert c.get(path+'/analysis').json()['state']=='available'


def test_price_and_policy_impacts_survive_without_model():
    c = session('enterprise')
    options = dict(review_mode='explore',import_month='2027-01',price_basis='到店',
                   buyer_ceiling=490000,seller_floor=510000)
    _, first = create(c,**options)
    options.update(series=first['series'],base_version=1,import_month='2027-10',buyer_ceiling=515000)
    path, second = create(c,**options)
    assert '不再匹配 · 进口增值税期间' in str(second['impacts'])
    assert '-20,000 变为 +5,000 THB' in str(second['impacts'])
    options.update(base_version=2,currency='USD')
    _, third = create(c,**options)
    assert '不跨版本比较' in str(third['impacts'])
    options.update(base_version=3,price_basis='')
    _, fourth = create(c,**options)
    assert '价差不再适用' in str(fourth['impacts'])
    assert c.get(path).json()==second


def test_scalar_refs_must_be_exact_and_unambiguous(model,monkeypatch):
    c = session('enterprise')
    path,_ = create(c,review_mode='explore',import_month='2027-01')
    fake = qa_service.model_json
    def ask():
        return c.post(path+'/analysis',json={'confirmed':True})
    for bad in ('P999','M1,M2',None,['M1']):
        def invalid(messages):
            response = fake(messages)
            item = response['summary']
            item.pop('refs')
            item['ref'] = bad
            return response
        monkeypatch.setattr(qa_service,'model_json',invalid)
        assert ask().json()['detail']['reason']=='SOURCE_SCOPE'
    def conflict(messages):
        response = fake(messages)
        response['summary']['ref']='M1'
        return response
    monkeypatch.setattr(qa_service,'model_json',conflict)
    assert ask().json()['detail']['reason']=='CONFLICTING_REFS'
    def scalar(messages):
        response = fake(messages)
        for item in response.values():
            item['ref']=item.pop('refs')[0]
        return response
    monkeypatch.setattr(qa_service,'model_json',scalar)
    assert ask().json()['analysis']['sections']['summary']['refs']==['M1']


def test_cross_topic_claim_is_flagged_without_fabricating_citations(model,monkeypatch):
    c = session('enterprise')
    path,_ = create(c)
    fake = qa_service.model_json
    def mixed(messages):
        result = fake(messages)
        result['summary'] = dict(text='销量同比上升，充电配套一般，需关注消费税。',ref='M1')
        return result
    monkeypatch.setattr(qa_service,'model_json',mixed)
    result = c.post(path+'/analysis',json={'confirmed':True}).json()['analysis']
    item = result['sections']['summary']
    assert item['refs']==['M1']
    assert len(item['warnings'])==3
    assert '充电设施、消费税' in item['warnings'][0]
    assert c.get(path+'/analysis').json()['analysis']==result
    assert 'warnings' not in result['sections']['action']


def test_enterprise_conditions_are_not_market_sources(model):
    c = session('enterprise')
    path,_ = create(c,review_mode='explore',import_month='2027-01',business_note='没有售后渠道',
                    buyer_ceiling=1234567, seller_floor=1600000, price_basis='到店')
    result = c.post(path+'/analysis',json=dict(confirmed=True,include_note=True,
                   include_prices=True)).raise_for_status().json()['analysis']
    assert result['sections']['business_fit']['refs']==['E1']
    assert result['sections']['negotiation']['refs']==['E2']
    for key in ('E1','E2'):
        assert result['evidence'][key]['kind']=='enterprise' and not result['evidence'][key]['refs']
    assert '没有售后渠道' not in str(result) and '1234567' not in str(result)
    assert all(k.startswith('M') for k in model[0]['sections']['market'])
    assert all(k.startswith('P') for k in model[0]['sections']['policy'])


def test_private_inputs_alone_never_unlock_interpretation(model):
    c = session('enterprise')
    path,_ = create(c,review_mode='strict',business_note='暂无售后网点',buyer_ceiling=500000)
    assert c.post(path+'/analysis',json=dict(confirmed=True,include_note=True,
                  include_prices=True)).json()['detail']['code']=='NO_REPORT_EVIDENCE'
    assert not model


def test_market_cannot_be_cited_for_business_note(model,monkeypatch):
    c = session('enterprise')
    path,_ = create(c,business_note='暂无售后网点')
    fake=qa_service.model_json
    def wrong(messages):
        output=fake(messages)
        output['business_fit']['refs']=['M1']
        return output
    monkeypatch.setattr(qa_service,'model_json',wrong)
    res=c.post(path+'/analysis',json={'confirmed':True,'include_note':True})
    assert res.json()['detail']['reason']=='SOURCE_SCOPE'


def test_authorized_enterprise_and_public_basis_are_separate(model,monkeypatch):
    c = session('enterprise')
    path,_ = create(c,review_mode='explore',import_month='2027-01',business_note='曼谷试销')
    fake = qa_service.model_json
    def submit():
        return c.post(path+'/analysis',json=dict(confirmed=True,include_note=True))
    for key in ('E1','P999', ['M1']):
        def bad(messages):
            response = fake(messages)
            response['business_fit']['support'] = key
            return response
        monkeypatch.setattr(qa_service,'model_json',bad)
        assert submit().json()['detail']['reason']=='SUPPORT_SCOPE'
    def wrapped(messages):
        assert 'negotiation' not in messages[0]['content']
        response = fake(messages)
        response['business_fit'].update(text='先核验消费税条件，再安排试销。',support='P1')
        return {'sections':response}
    monkeypatch.setattr(qa_service,'model_json',wrapped)
    data = submit().raise_for_status().json()['analysis']
    assert data['sections']['business_fit']['refs']==['E1','P1']
    assert 'warnings' not in data['sections']['business_fit']
    assert data['evidence']['P1']['refs'][0]['version']


def test_missing_section_diagnostics_do_not_echo_private_text(model,monkeypatch):
    c = session('enterprise')
    path,_ = create(c,business_note='内部试销安排')
    fake=qa_service.model_json
    def missing(messages):
        output = fake(messages)
        output['内部试销安排']=output.pop('business_fit')
        return {'sections':output}
    monkeypatch.setattr(qa_service,'model_json',missing)
    response = c.post(path+'/analysis',json=dict(confirmed=True,include_note=True))
    assert response.status_code==502 and '内部试销安排' not in response.text
    assert response.json()['detail']['missing']==['business_fit']
    assert response.json()['detail']['unexpected_count']==1


def test_template_recovery_does_not_resend_or_infer_content(model,monkeypatch):
    c = session('enterprise')
    path,_ = create(c,business_note='曼谷试销')
    fake=qa_service.model_json
    def wrapped(messages):
        output=fake(messages)
        assert set(output)==set(model[-1]['output_template'])
        assert 'negotiation' not in model[-1]['output_template']
        output['businessFit']=output.pop('business_fit')
        return {'output_template':output}
    monkeypatch.setattr(qa_service,'model_json',wrapped)
    result=c.post(path+'/analysis',json=dict(confirmed=True,include_note=True)).raise_for_status().json()
    assert result['analysis']['normalized']==['key_format','wrapper']
    assert result['analysis']['sections']['business_fit']['refs']==['E1']
    assert c.get(path+'/analysis').json()==result and len(model)==1


def test_conflicting_normalized_sections_are_rejected(model,monkeypatch):
    c=session('enterprise')
    path,_=create(c,business_note='曼谷试销')
    fake=qa_service.model_json
    def conflict(messages):
        output=fake(messages)
        output['businessFit']=output['business_fit']
        return output
    monkeypatch.setattr(qa_service,'model_json',conflict)
    response=c.post(path+'/analysis',json=dict(confirmed=True,include_note=True))
    assert response.status_code==502
    assert response.json()['detail']['reason']=='DUPLICATE_SECTION'


def test_checking_charging_conditions_is_not_coverage_evidence():
    from app.report_analysis import review_warnings
    note = [dict(label='企业说明', detail='拟向曼谷车队试销')]
    assert not review_warnings('建议先核实当地车队需求、充电与售后条件，再推进试销。',note)
    assert not review_warnings('确认采购与充电条件。',note)
    assert review_warnings('确认采购与充电条件，曼谷充电网络充足。',note)
    assert review_warnings('建议先确认充电条件充足。',note)


def test_trade_and_sales_totals_cannot_establish_enterprise_costs_or_segments():
    from app.report_analysis import review_warnings
    imports = [dict(label='纯电动乘用车进口额',detail='年度统计')]
    sales = [dict(label='电动乘用车销量',detail='年度统计')]
    assert review_warnings('可估算采购与物流预算。',imports)
    assert not review_warnings('进口额不能估算企业预算。',imports)
    assert review_warnings('可用于评估目标车型所在细分市场的规模和竞争。',sales)
    assert not review_warnings('不能评估细分市场规模。',sales)
