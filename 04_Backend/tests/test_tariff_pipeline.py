import json
import time

import httpx
import pytest

from app import tariff_collect as tc, tariff_monitor as tm
from test_auth_versions import session

CSV = b'reporter_code,reporting_economy,data_type,year,coverage\nC764,Thailand,Tariffs,2024,Yes\nC360,Indonesia,Tariffs,2024,N/A\nC764,Thailand,Imports,2025,Yes\n'
BASE='/api/updates/tariffs'


def sample(rate=50, digest='a'):
    return dict(status='ok',rates={k:rate for k in tc.HS},digest=digest*64,attempts=[])


def test_coverage_is_not_duty_data(monkeypatch):
    monkeypatch.delenv('WTO_TTD_KEY',raising=False)
    assert tc.collect('wto-idb',None)['status']=='no_key'
    monkeypatch.setenv('WTO_TTD_KEY','example-private-token')
    def respond(req):
        assert str(req.url)==tc.WTO
        assert req.headers['Ocp-Apim-Subscription-Key']=='example-private-token'
        return httpx.Response(200,content=CSV)
    with httpx.Client(transport=httpx.MockTransport(respond)) as c:
        result=tc.collect('wto-idb',c)
    assert result['years']=={'泰国':{'2024':'Yes'},'印度尼西亚':{'2024':'N/A'}}
    assert 'rates' not in result and 'private-token' not in json.dumps(result)
    with pytest.raises(ValueError):
        tc.coverage(CSV.replace(b'C360',b'C156'))
    with pytest.raises(ValueError):
        tc.coverage(CSV+b'C764,Thailand,Tariffs,2024,No\n')


@pytest.mark.parametrize('code',[302,401,403,429])
def test_no_secret_redirect_or_repeated_auth_failure(monkeypatch,code):
    monkeypatch.setenv('WTO_TTD_KEY','never-export')
    calls=[]
    def respond(req):
        calls.append(req.url)
        return httpx.Response(code,headers={'location':'https://example.org'},text='never-export')
    with httpx.Client(transport=httpx.MockTransport(respond)) as c:
        result=tc.collect('wto-idb',c)
    assert result['status']=='failed' and len(calls)==1
    assert 'never-export' not in json.dumps(result)


def test_table_layout_and_incomplete_document():
    raw='ลดลงเหลือ\n8703.80.97 00 sedan 200 - - 80 - -\n8703.80.98 00 other 200 - - 80 - -'
    assert tc.parse_rows('th-base',raw)['rates']=={k:80 for k in tc.HS}
    for bad in (raw+ '\n'+raw,raw.replace('80 - -','-'),raw.replace('8703.80.97','8703.80.9701')):
        with pytest.raises(ValueError): tc.parse_rows('th-base',bad)
    idn='Bea Masuk ACFTA\n10129 8703.80.97 Sedan 50,00%\n10130 8703.80.98 Other 50,00%'
    assert tc.parse_rows('id-acfta',idn)['rates']=={k:50 for k in tc.HS}
    with pytest.raises(ValueError): tc.parse_rows('id-base',idn)
    for raw in (b'<html>Access denied',b'%PDF-1.7 incomplete'):
        with pytest.raises(ValueError):tc.parse('th-base',raw)


def test_retry_fallback_and_no_leak(monkeypatch):
    calls=[]
    monkeypatch.setattr(tc.time,'sleep',lambda _:None)
    monkeypatch.setenv('WTO_TTD_KEY','private')
    def respond(req):
        calls.append(str(req.url))
        assert 'Ocp-Apim-Subscription-Key' not in req.headers
        if len(calls)==1:raise httpx.ReadTimeout('failed')
        return httpx.Response(503 if len(calls)==2 else 200,content=b'fixture')
    monkeypatch.setattr(tc,'parse',lambda k,b:dict(rates={'87038097':50}))
    with httpx.Client(transport=httpx.MockTransport(respond)) as c:
        r=tc.collect('id-base',c)
    assert calls[0]==calls[1]!=calls[2] and r['status']=='ok' and len(r['attempts'])==2


def test_status_failure_retention_conflicts_and_receipt():
    admin=session('admin')
    assert session('enterprise').get(BASE).status_code==403
    assert session('analyst').post(BASE+'/id-base/check').status_code==403
    assert admin.post(BASE+'/unlisted/check').status_code==404
    at=time.time()-400
    tm.record('id-base',sample(),at)
    def get():return {v['key']:v for v in admin.get(BASE).json()['items']}
    assert get()['id-base']['priority']=='unread'
    assert admin.post(BASE+'/id-base/seen',json={'digest':'a'*64}).status_code==200
    tm.record('id-base',sample(),at+1)
    assert get()['id-base']['priority']=='seen'
    tm.record('id-base',dict(status='failed',attempts=[]),at+2)
    assert get()['id-base']['priority']=='refresh' and get()['id-base']['sample']['rates']['87038097']==50
    tm.record('id-base',sample(60,'b'),at+3)
    tm.record('id-bkpm',sample(50,'c'),at+4)
    assert admin.post(BASE+'/id-base/seen',json={'digest':'a'*64}).status_code==409
    assert get()['id-base']['priority']==get()['id-bkpm']['priority']=='conflict'
    tm.record('th-base',sample(80),at-32*tm.DAY)
    assert get()['th-base']['stale']


def test_scheduler_opt_in_and_claim(monkeypatch):
    monkeypatch.delenv('TARIFF_SYNC',raising=False)
    monkeypatch.setattr(tm,'collect',lambda k,c:sample(80))
    tm.scheduled()
    assert all(i['status']=='never' for i in tm.status()['items'])
    monkeypatch.setenv('TARIFF_SYNC','1')
    tm.scheduled()
    assert tm.claim('th-base') is None
    assert tm.claim('th-acfta') and tm.claim('th-acfta') is None
    assert sum(i['status']=='ok' for i in tm.status()['items'])==1


def test_frozen_owner_only_alerts():
    client=session('enterprise')
    report=client.post('/api/reports',json=dict(country='泰国',product_type='vehicle',market_year=2025,
        review_mode='explore',import_month='2027-01')).raise_for_status().json()
    url='/api/reports/'+report['series']+'/1'
    alert=url+'/source-changes'
    assert session('analyst').get(alert).status_code==404
    assert client.get(alert).json()=={'changes':[],'alerts':[]}
    tm.record('id-base',sample(60),time.time())
    assert client.get(alert).json()['alerts']==[]
    tm.record('th-base',sample(60),time.time())
    row=report['screening']['evidence'][0]
    session('admin').put('/api/sources/'+row['id'],json={'expected_version':row['version'],
        'summary':row['summary'],'reviewStatus':'已人工复核'}).raise_for_status()
    d=client.get(alert).json()
    assert len(d['alerts'])==2 and d['changes'][0]['source_id']==row['id']
    assert report==client.get(url).json()


def test_real_snapshots_and_idempotent_seed():
    from app.import_seed import import_seed
    import_seed()
    import_seed()
    with tm.engine().connect() as c:
        assert len(c.execute(tm.runs.select()).all())==5
    items=tm.status()['items']
    assert sum(len(i['sample'].get('rates',{})) for i in items)==10
    for item in items:
        if item['sample']:
            assert not item['issues'] and not item.get('disagreements')
            assert item['sample']['url'] in item['urls']
            assert item['sample']['bundled'] and len(item['sample']['digest'])==64


def test_annex_vertical_alignment_rejects_shift():
    text='LAMPIRAN IV MFN\n8703.80.97 Sedan 15% 50%\nMobil lainnya 15% 50%\n(termasuk\nstation wagon\nCBU 8703.80.98 dan mobil'
    assert tc.parse_rows('id-bkpm',text)['rates']=={h:50 for h in tc.HS}
    with pytest.raises(ValueError):
        tc.parse_rows('id-bkpm',text.replace('station wagon','station\nwagon'))


def test_weekly_success_daily_retry_and_unresolved_conflicts():
    at=time.time()-2*tm.DAY
    tm.record('id-base',sample(20),at)
    assert not tm.acknowledge('id-base','a'*64,'admin')
    assert not tm.claim('id-base',automatic=True)
    tm.record('id-bkpm',dict(status='failed',attempts=[]),at)
    assert tm.claim('id-bkpm',automatic=True)
    tm.record('th-base',sample(80),at-6*tm.DAY)
    assert tm.claim('th-base',automatic=True)


def test_upload_cli_and_queue_permissions(tmp_path,monkeypatch):
    src=tmp_path/'test.csv'
    src.write_bytes(CSV)
    tm.import_document('wto-idb',src)
    assert next(x for x in tm.status()['items'] if x['key']=='wto-idb')['sample']['local']
    admin=session('admin')
    monkeypatch.setattr(tm,'collect',lambda k,c:sample(80))
    assert admin.post(BASE+'/th-base/check').status_code==202
    assert admin.post(BASE+'/th-base/check').status_code==409
    assert next(x for x in tm.status()['items'] if x['key']=='th-base')['priority']=='unread'


def test_notification_window_is_scoped_and_does_not_supply_rates():
    session('enterprise')
    import time
    now = time.time()
    tm.record('wto-idb',dict(status='ok', **tc.coverage(CSV)),now)
    th = tm.notification_window('泰国','2024-04')
    assert th['target_flag']=='Yes' and th['latest_year']=='2024'
    assert 'rates' not in th and not th['stale']
    assert tm.notification_window('泰国','2027-03')['target_flag'] is None
    other = tm.notification_window('印度尼西亚','2024-08')
    assert other['target_flag']=='N/A' and other['latest_year'] is None
    tm.record('wto-idb',dict(status='failed'),now+1)
    assert tm.notification_window('泰国')['stale']
