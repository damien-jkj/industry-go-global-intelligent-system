import pytest
from sqlalchemy import select
from app.database import engine, watches
from app.market_agent import reconcile
from app.admission import admit
from test_admission import sample
from test_discovery import FEED, URL, svc, mock_site
from test_updates import client, prime


def test_exact_same_source_disagreement_is_not_an_average():
    points = [dict(id=str(i), origin='IEA', value=v, qualifier='')
              for i,v in enumerate((80400,80800))]
    cell = reconcile(points)
    assert cell['conflict'] and cell['value'] is None
    points[1]['qualifier']='约'
    assert reconcile(points)['value']==80400


def test_standard_does_not_relabel_a_different_population():
    assert not admit([sample(coverage='仅纯电出租车')], 'standard')


def test_bad_other_year_cannot_hide_a_conflict():
    other = dict(sample(value=13),id='b')
    other['observations'].append(sample(period='2024',value=-5)['observations'][0])
    assert not admit([sample(),other], 'standard')


@pytest.mark.parametrize('mixed',[False,True])
def test_failed_fetch_is_not_a_successful_scan(monkeypatch,mixed):
    c=client()
    html=''.join(f'<a href="{URL}{i}">Thailand electric car report 2025</a>' for i in range(1+mixed))
    mock_site(monkeypatch,links=html)
    def article(url,*args):
        if url.endswith('0'):
            raise TimeoutError()
        return 'Thailand electric car sales market analysis. '*15,url
    monkeypatch.setattr(svc,'article_text',article)
    job=svc.scan(FEED,'admin',False)
    assert job['failed']==1 and job['added']==int(mixed)
    expected='partial' if mixed else 'failed'
    assert job['status']==expected
    assert c.get('/api/updates/jobs').json()['items'][0]['status']==expected
    with engine().connect() as db:
        assert not db.scalar(select(watches.c.last_success).where(watches.c.source_id==FEED))


def test_older_candidate_cannot_supersede_latest_fetch(monkeypatch):
    c=client()
    sid='IEA-2026-TH'
    prime(sid)
    def fetch(text):
        monkeypatch.setattr('app.refresh_service.fetch_text',lambda url:(text*40,url))
        return c.post('/api/updates/check',json={'source_id':sid,'use_ai':False}).json()['candidate_id']
    def publish(key):
        return c.post('/api/updates/candidates/'+key+'/decision',json={
            'action':'publish','summary':'reviewed','period':'2025','scope':'TH'})
    a,b=fetch('original A'),fetch('new B')
    assert a and b
    assert publish(a).status_code==409
    assert c.get('/api/sources/'+sid).json()['version']==1
    assert publish(b).status_code==200


def test_recheck_after_version_conflict_can_create_current_candidate(monkeypatch):
    c=client()
    sid='IEA-2026-TH'
    prime(sid)
    monkeypatch.setattr('app.refresh_service.fetch_text',lambda url:('new text '*50,url))
    def check():
        return c.post('/api/updates/check',json={'source_id':sid,'use_ai':False}).json()
    a=check()
    c.put('/api/sources/'+sid,json={'expected_version':1,'summary':'Edited','reviewStatus':'待人工复核'}).raise_for_status()
    b=check()
    assert b['status']=='candidate' and b['candidate_id']!=a['candidate_id']
    assert check()['status']=='unchanged'


def test_empty_listing_does_not_advance_last_success(monkeypatch):
    client()
    mock_site(monkeypatch)
    assert svc.scan(FEED,'admin',False)['status']=='completed'
    def last_success():
        with engine().connect() as db:
            return db.scalar(select(watches.c.last_success).where(watches.c.source_id==FEED))
    previous=last_success()
    assert previous
    mock_site(monkeypatch,links='<html>no listing</html>')
    assert svc.scan(FEED,'admin',False)['status']=='no_links'
    assert last_success()==previous
