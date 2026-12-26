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
        return {name: dict(text='建议核实渠道库存。', refs=[ids[0]])
                for name,ids in payload['sections'].items()}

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
