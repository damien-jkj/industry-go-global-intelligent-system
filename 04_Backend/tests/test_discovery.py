import json
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app
from app.database import engine,discoveries
from app import discovery_service as svc

FEED='discovery:iea-reports'
URL='https://www.iea.org/reports/thailand-electric-car-market-new'

def client(role='admin'):
    c=TestClient(app)
    token=c.post('/api/auth/login',json={'account':role,'password':'Demo123!'}).json()['token']
    c.headers['Authorization']='Bearer '+token
    return c

def mock_site(monkeypatch,links=None,text=None):
    html=links or '<a href="'+URL+'?utm_source=x#part">Thailand electric car market report 2026</a>'
    monkeypatch.setattr(svc,'download_html',lambda url:('',url) if url.endswith('/robots.txt') else (html,url))
    monkeypatch.setattr(svc,'fetch_text',lambda url:(text or 'Thailand electric car sales market analysis. '*15,url))
    monkeypatch.setattr(svc.time,'sleep',lambda _:None)


def test_discovery_is_admin_only_and_schedule_claim(monkeypatch):
    assert client('enterprise').get('/api/discovery/feeds').status_code==403
    c=client();mock_site(monkeypatch)
    assert len(c.get('/api/discovery/feeds').json()['items'])==24
    assert c.put('/api/discovery/feeds/'+FEED+'/schedule',json={'enabled':True,'interval_hours':24}).status_code==200
    assert svc.scan(FEED,'scheduler',False,scheduled=True)['added']==1
    assert svc.scan(FEED,'scheduler',False,scheduled=True)['status']=='busy'


def test_new_document_review_and_idempotent_discovery(monkeypatch):
    c=client();mock_site(monkeypatch)
    before=c.get('/api/sources').json()['total']
    r=c.post('/api/discovery/scan',json={'feed_id':FEED,'use_ai':False}).json()
    assert r['added']==1
    assert c.get('/api/sources').json()['total']==before
    item=c.get('/api/discovery/candidates').json()['items'][0]
    assert item['url']==URL and not item['model_used']
    assert c.post('/api/discovery/scan',json={'feed_id':FEED}).json()['duplicates']==1
    path='/api/discovery/candidates/'+item['url_key']+'/decision'
    assert c.post(path,json={'action':'publish'}).status_code==422
    payload={'action':'publish','title':'Reviewed market report','country':item['record']['countries'][0],'industry':item['record']['industries'][0],'kind':'市场数据','published':'2026-11','summary':'Reviewed quantitative source','period':'2026','scope':'Reviewed country and definition','confirmed':True}
    result=c.post(path,json=payload);assert result.status_code==200
    row=c.get('/api/sources/'+result.json()['source_id']).json()
    assert row['version']==1 and row['reviewStatus']=='已人工复核' and row['curation']=='manual'
    assert len(c.get('/api/sources/'+row['id']+'/versions').json()['items'])==1
    assert c.post(path,json=payload).status_code==409
    assert c.get('/api/sources').json()['total']==before+1


def test_published_url_and_hash_dedup(monkeypatch):
    c=client();existing=c.get('/api/sources').json()['items'][0]
    # Canonical aliases are suppressed before fetching an already registered page.
    feed=svc.FEEDS[0]
    monkeypatch.setattr(svc,'listing_links',lambda *args:[(existing['url'],'Thailand electric car sales')])
    mock_site(monkeypatch)
    assert svc.scan(FEED,'admin',False)['duplicates']==1
    monkeypatch.setattr(svc,'listing_links',lambda *args:[(URL,'Thailand electric car sales')])
    assert svc.scan(FEED,'admin',False)['added']==1
    monkeypatch.setattr(svc,'listing_links',lambda *args:[(URL+'-alias','Thailand electric car sales')])
    assert svc.scan(FEED,'admin',False)['duplicates']==1


def test_robots_failure_dynamic_pages_and_url_restriction(monkeypatch):
    client();mock_site(monkeypatch)
    monkeypatch.setattr(svc,'download_html',lambda url:('User-agent: *\nDisallow: /reports',url))
    assert svc.scan(FEED,'admin',False)['status']=='failed'
    mock_site(monkeypatch,links='<div>Dynamic page without links</div>')
    assert svc.scan(FEED,'admin',False)['status']=='no_links'
    feed=svc.FEEDS[0]
    links='<a href="https://evil.example/reports/electric-car">Electric car market Thailand</a><a href="/reports/foo?utm_source=a#x">Electric car market Thailand</a><a href="/reports/foo?utm_source=b">Electric car market Thailand</a>'
    assert svc.listing_links(links,feed['url'],feed)==[('https://www.iea.org/reports/foo','Electric car market Thailand')]


def test_discovery_bounded_attempts_and_ai_failure(monkeypatch):
    c=client()
    mock_site(monkeypatch,links=''.join(f'<a href="/reports/thailand-electric-car-{i}">Thailand electric car sales {i}</a>' for i in range(5)))
    monkeypatch.setattr(svc,'fetch_text',lambda url:('Thailand electric car sales report '+url+' content '*25,url))
    def fail(*args):raise RuntimeError('Model unavailable')
    monkeypatch.setattr(svc,'make_summary',fail)
    r=svc.scan(FEED,'admin',True)
    assert r['added']==3 and r['fetched']==3 and r['deferred']==2
    assert all(not r['model_used'] for r in c.get('/api/discovery/candidates').json()['items'])
    r=svc.scan(FEED,'admin',False)
    assert r['added']==2 and r['duplicates']==3


def test_rejected_document_not_repeated(monkeypatch):
    c=client();mock_site(monkeypatch)
    svc.scan(FEED,'admin',False)
    item=c.get('/api/discovery/candidates').json()['items'][0]
    assert c.post('/api/discovery/candidates/'+item['url_key']+'/decision',json={'action':'reject'}).status_code==200
    assert svc.scan(FEED,'admin',False)['duplicates']==1

def test_report_follows_actual_online_summary_link_once(monkeypatch):
    from urllib.robotparser import RobotFileParser
    robots=RobotFileParser();robots.parse([])
    chapter=URL+'/executive-summary'
    monkeypatch.setattr(svc,'download_html',lambda url:('<a href="'+chapter+'">Executive summary</a><a href="https://evil.example/executive-summary">Executive summary</a>',url))
    fetched=[]
    def text(url):fetched.append(url);return 'Thailand electric car sales source text',url
    monkeypatch.setattr(svc,'fetch_text',text)
    assert svc.article_text(URL,svc.FEEDS[0],robots)[1]==chapter
    assert fetched==[chapter]
