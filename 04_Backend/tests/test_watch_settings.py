from sqlalchemy import update
from app.database import engine, watches
from app import refresh_service as refresh, discovery_service as discovery
from test_discovery import client, mock_site, FEED


def test_scheduled_discovery_reuses_admin_filters_and_opt_out(monkeypatch):
    c = client()
    mock_site(monkeypatch)
    path = f"/api/discovery/feeds/{FEED}/schedule"
    cfg = dict(enabled=True, interval_hours=24, use_ai=False,
               filters=dict(countries=['泰国'], require_quantitative=True, min_score=20))
    assert c.put(path, json=cfg).status_code == 200
    assert c.put(path, json={**cfg, 'filters':{'min_score':101}}).status_code == 422
    saved = next(f['watch'] for f in c.get('/api/discovery/feeds').json()['items'] if f['id']==FEED)
    assert saved['filters']['countries']==['泰国'] and not saved['use_ai']
    assert FEED in refresh.due_sources()
    result = discovery.scan(FEED,'scheduler',scheduled=True)
    assert result['filter_policy']==saved['filters']
    assert result['added']==0 and result['filtered']==1
    assert discovery.scan(FEED,'scheduler',scheduled=True)['status']=='busy'
    calls=[]
    monkeypatch.setattr(discovery, 'make_summary', lambda *a: calls.append(1))
    cfg['filters']['require_quantitative']=False
    c.put(path,json=cfg).raise_for_status()
    assert discovery.scan(FEED,'scheduler',scheduled=True)['added']==1
    assert not calls
    c.put(path,json=dict(enabled=False,interval_hours=24)).raise_for_status()
    assert FEED not in refresh.due_sources()
    assert discovery.scan(FEED,'scheduler',scheduled=True)['status']=='busy'


def test_original_schedule_failure_recovery_and_model_opt_in(monkeypatch):
    c = client()
    sid='IEA-2026-TH'
    path=f'/api/updates/sources/{sid}/schedule'
    cfg=dict(enabled=True,interval_hours=24,use_ai=False)
    c.put(path,json=cfg).raise_for_status()
    calls=[]
    def fetch(url):
        if not calls:
            calls.append('failed')
            raise TimeoutError()
        return ('test content '*30,url)
    monkeypatch.setattr(refresh,'fetch_text',fetch)
    monkeypatch.setattr(refresh,'make_summary',lambda *a: calls.append('AI') or ('summary',True,'test'))
    def run():
        return refresh.check_source(sid,'scheduler',scheduled=True)['status']
    assert run()=='failed' and run()=='busy'
    with engine().begin() as conn:
        conn.execute(update(watches).where(watches.c.source_id==sid).values(next_due=0,last_hash='old'))
    assert run()=='candidate' and calls==['failed']
    c.put(path,json={**cfg,'use_ai':True}).raise_for_status()
    monkeypatch.setattr(refresh,'fetch_text',lambda url:('new text '*45,url))
    assert run()=='candidate' and calls==['failed','AI']


def test_latest_failure_keeps_previous_success_and_safe_reason(monkeypatch):
    c = client()
    sid = 'IEA-2026-TH'
    def state():
        rows = c.get('/api/updates/sources').raise_for_status().json()['items']
        return next(r['watch'] for r in rows if r['id']==sid)
    monkeypatch.setattr(refresh,'fetch_text',lambda url:('first document '*30,url))
    refresh.check_source(sid,'admin',False)
    previous = state()['last_success']
    assert previous
    def fail(url):
        raise TimeoutError('internal details')
    monkeypatch.setattr(refresh,'fetch_text',fail)
    refresh.check_source(sid,'admin',False)
    current = state()
    assert current['last_success']==previous
    assert current['latest']['status']=='failed'
    assert current['latest']['message']=='读取超时，请稍后重试'


def test_feed_reports_reason_on_its_own_watch(monkeypatch):
    import json
    c=client()
    mock_site(monkeypatch)
    def fail(*args):
        raise ValueError('UNREADABLE_TEXT')
    monkeypatch.setattr(discovery,'article_text',fail)
    discovery.scan(FEED,'admin',False)
    feeds=c.get('/api/discovery/feeds').raise_for_status().json()['items']
    job=next(f['watch']['latest'] for f in feeds if f['id']==FEED)
    assert job['status']=='failed' and '乱码' in json.loads(job['message'])['notes'][0]
