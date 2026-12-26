from test_auth_versions import session
from fastapi.testclient import TestClient
from app.main import app

base = dict(country='泰国', product_type='vehicle', market_year=2025, currency='THB')


def test_versions_are_frozen_and_private(monkeypatch):
    assert TestClient(app).get('/api/reports').status_code == 401
    c = session('enterprise')
    post = lambda **kwargs: c.post('/api/reports',json={**base,**kwargs})
    a = post().raise_for_status().json()
    assert a['metrics'][0]['value']==138000 and a['growth']==71.64
    assert a['previous_sales']['value']==80400
    assert not a['model_used'] and a['screening']['tariff_rate'] is None
    path = '/api/reports/'+a['series']+'/1'
    other = session('analyst')
    assert other.get(path).status_code==404 and other.get('/api/reports').json()==[]
    edit = dict(series=a['series'],base_version=1,buyer_ceiling=490000,seller_floor=510000,
                price_basis='曼谷含运费',business_note='考虑通勤市场')
    assert post(**edit,country='印度尼西亚').status_code==422
    assert other.post('/api/reports',json={**base,**edit}).status_code==404
    b = post(**edit).raise_for_status().json()
    assert b['version']==2 and b['pricing']['gap']==-20000 and 'business_note' in b['changes']
    assert post(**edit).status_code==409
    monkeypatch.setattr('app.reports.read_sources', lambda: [])
    assert c.get(path).json()==a
    assert post(buyer_ceiling=10,seller_floor=20).json()['pricing']['gap'] is None


def test_scope():
    c = session('enterprise')
    def generate(**kw):
        return c.post('/api/reports',json={**base,**kw}).raise_for_status().json()
    battery = generate(product_type='battery')
    assert '行业背景' in battery['summary'] and not battery['screening']['retail_references']
    idn = generate(country='印度尼西亚',review_mode='explore')
    assert idn['metrics'][0]['value']==115300 and '泰国' not in str(idn)
    assert idn['screening']['matched']
    strict = generate(review_mode='strict')
    assert not strict['sources'] and not strict['screening']['process_guides']
    assert strict['growth'] is None and strict['metrics'][0]['value'] is None


def test_id_bev_note_preserved_in_report():
    c = session('enterprise')
    report = c.post('/api/reports',json={**base,'country':'印度尼西亚','review_mode':'explore',
                                         'import_month':'2027-01','currency':'IDR'}).raise_for_status().json()
    item, = [m for m in report['screening']['matched'] if m['source_id']=='ID-PM87-BEV']
    assert 'PM 87/2020' in item['note']['locator'] and '电池性能' in item['note']['text']
    assert report['screening']['tariff_rate'] is None


def test_thai_report_approval_evidence():
    c = session('enterprise')
    report = c.post('/api/reports',json={**base,'review_mode':'explore',
                                         'import_month':'2027-01'}).raise_for_status().json()
    item, = [m for m in report['screening']['matched'] if m['source_id']=='TH-DLT-EV-TYPE-2565']
    assert item['note']['reference_url']=='https://legal.dlt.go.th/gen2/article/701'
    assert 'UN R100' in item['note']['text'] and '生产一致性' in item['reason']
    assert report['screening']['eligibility'] is None


def test_historical_schedules_in_report_snapshot(monkeypatch):
    from app.tariff_history import TABLES
    c = session('enterprise')
    post = lambda **kw: c.post('/api/reports',json={**base,'review_mode':'explore',**kw}).raise_for_status().json()
    th = post()
    assert th['screening']['tariff_history']['acfta']['percent']==0
    assert th['screening']['tariff_rate'] is None
    idn = post(country='印度尼西亚',currency='IDR')
    for report in (th,idn):
        rule = report['screening']['tariff_history']['origin_rule']
        assert rule['heading']=='8703' and rule['threshold_percent']==40
        assert len(rule['sources'])==2 and report['screening']['eligibility'] is None
    assert idn['screening']['tariff_history']['acfta']['percent']==50
    assert 'customs.go.th' not in str(idn)
    assert post(product_type='battery')['screening']['tariff_history'] is None
    monkeypatch.delitem(TABLES,'泰国')
    assert post()['screening']['tariff_history'] is None
    assert c.get('/api/reports/'+th['series']+'/1').json()==th
