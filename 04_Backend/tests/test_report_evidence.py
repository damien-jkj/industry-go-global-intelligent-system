import json
import pytest
from test_auth_versions import session
from test_live_reports import base

body = {**base, 'review_mode':'explore', 'import_month':'2027-01'}


def revision(c, mode='explore'):
    result = c.post('/api/decision/scan', json={'industry':'新能源汽车',
        'countries':['泰国','印度尼西亚'], 'review_mode':mode}).raise_for_status().json()
    return result['markets'][0]['scan_revision']


def test_scan_change_prevents_silent_replacement(monkeypatch):
    c = session('enterprise')
    old = revision(c)
    req = {**body, 'scan_revision':old}
    first = c.post('/api/reports', json=req).raise_for_status().json()
    assert first['scan_revision'] == old and 'scan_revision' not in first['inputs']
    path = f"/api/reports/{first['series']}/1/evidence"
    frozen = c.get(path).raise_for_status().json()
    admin = session('admin')
    url = '/api/sources/TISI-3026-LICENCE-INDEX'
    admin.put(url, json=dict(expected_version=1, summary=admin.get(url).json()['summary'],
                             reviewStatus='已人工复核')).raise_for_status()
    assert revision(c) != old
    monkeypatch.setattr('app.qa_service.model_json', lambda *_: pytest.fail('unexpected model call'))
    for route, params in [('/api/reports',req),('/api/decision/analyze',
            dict(country='泰国',industry='新能源汽车',review_mode='explore',scan_revision=old))]:
        res = c.post(route, json=params)
        assert res.status_code == 409 and res.json()['detail']['code']=='SCAN_CHANGED'
    assert len(c.get('/api/reports').json()) == 1
    assert c.get(path).json() == frozen
    assert c.post('/api/reports',json={**req,'scan_revision':revision(c)}).is_success


def test_evidence_is_private_and_frozen(monkeypatch):
    c = session('enterprise')
    req = dict(body, business_note='内部客户名单',price_basis='秘密报价',buyer_ceiling=9876543)
    first = c.post('/api/reports',json=req).raise_for_status().json()
    path = '/api/reports/'+first['series']
    get = lambda v: c.get(f'{path}/{v}/evidence').raise_for_status().json()
    one = get(1)
    raw = json.dumps(one,ensure_ascii=False)
    assert all(x not in raw for x in ('内部客户名单','秘密报价','9876543','buyer_ceiling','origin_hint'))
    assert one['market']['metrics'][0]['value']==138000
    assert one['historical_only']['tariff']['usage']=='historical_comparison_only'
    assert session('analyst').get(path+'/1/evidence').status_code == 404
    assert c.get(path+'/2/evidence').status_code == 404
    c.post('/api/reports',json=dict(req,series=first['series'],base_version=1,
                                   import_month='2027-10')).raise_for_status()
    two = get(2)
    vat = 'RD-VAT-807-2026'
    assert vat in str(one['policy_leads']) and vat not in str(two['policy_leads'])
    assert vat in str(two['excluded'])
    monkeypatch.setattr('app.reports.read_sources',lambda: pytest.fail('no live lookup'))
    assert get(1)==one and get(2)==two


@pytest.mark.parametrize('mode',['strict','standard','explore'])
def test_report_scope(mode):
    c = session('enterprise')
    req = dict(body,review_mode=mode,scan_revision=revision(c,mode),import_month=None)
    assert c.post('/api/reports',json=dict(req,country='印度尼西亚')).status_code==409
    r = c.post('/api/reports',json=req).raise_for_status().json()
    data = c.get(f"/api/reports/{r['series']}/1/evidence").raise_for_status().json()
    assert data['scope']['review_mode']==mode
    if mode=='strict':
        assert not data['market']['metrics'] and not data['policy_leads']
        assert len(data['market']['missing'])==7
    elif mode=='standard':
        assert data['process_only'] and not data['historical_only']['tariff']
    else:
        assert data['month_required']
        assert all(not x['match']['start'] and not x['match']['end'] for x in data['policy_leads'])
