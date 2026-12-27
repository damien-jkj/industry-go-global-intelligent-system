import json
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app
from app.database import engine,refresh_jobs
from app import discovery_service as svc
from app.discovery_filter import assess,rank_links

FEED='discovery:iea-reports'
TITLE='Thailand electric car market sales'
TEXT='Thailand electric car market sales reached 100,000 vehicles, growing 25 percent. '*10
def evaluate(text=TEXT,**filters):
    return assess(TITLE,text,['泰国'],['新能源汽车'],svc.COUNTRIES,svc.TOPICS,filters)

def test_numbers_need_units_and_scope_must_match():
    assert evaluate(require_quantitative=True)['accepted']
    no_quantity=evaluate('Thailand electric car market report published 2026. '*10,require_quantitative=True)
    assert not no_quantity['accepted'] and no_quantity['numeric_clues']==[] and 'no_quantity' in no_quantity['reasons']
    assert 'country_scope' in evaluate(countries=['越南'])['reasons']
    assert 'industry_scope' in evaluate(industries=['跨境电商'])['reasons']
    assert 'thin_content' in evaluate('Thailand electric car sales 25%')['reasons']

def test_rank_before_budget_and_keep_stable_ties():
    links=[('a','Global electric vehicle policy'),('b','Thailand electric car sales rose 25%'),('c','Thailand electric car sales rose 25%')]
    assert [u for u,_ in rank_links(links,svc.COUNTRIES,svc.TOPICS)]==['b','c','a']
    assert evaluate()['score']==100
    assert evaluate(prefer_market=False)['score']==70
    assert not evaluate(min_score=100,text='Thailand electric car policy. '*10)['accepted']

def client():
    c=TestClient(app);r=c.post('/api/auth/login',json={'account':'admin','password':'Demo123!'})
    c.headers['Authorization']='Bearer '+r.json()['token'];return c

def site(monkeypatch):
    monkeypatch.setattr(svc,'download_html',lambda url:('',url) if url.endswith('/robots.txt') else ('<a href="/reports/new-thailand-ev">'+TITLE+'</a>',url))
    monkeypatch.setattr(svc,'fetch_text',lambda url:(TEXT,url))
    monkeypatch.setattr(svc.time,'sleep',lambda _:None)

def test_filter_before_model_call_and_persist_reason_counts(monkeypatch):
    c=client();site(monkeypatch)
    def forbidden(*args):raise AssertionError('Filtered content must not call model')
    monkeypatch.setattr(svc,'make_summary',forbidden)
    r=c.post('/api/discovery/scan',json={'feed_id':FEED,'filters':{'countries':['越南']}})
    assert r.status_code==200
    data=r.json();assert data['added']==0 and data['filtered']==1 and data['filter_reasons']['country_scope']==1
    assert c.get('/api/discovery/candidates').json()['items']==[]
    with engine().connect() as db:message=db.execute(select(refresh_jobs.c.message).where(refresh_jobs.c.id==data['job_id'])).scalar_one()
    saved=json.loads(message);assert len(message)<=300 and saved['filter_counts']['C']==1
    assert c.post('/api/discovery/scan',json={'feed_id':FEED,'filters':{'countries':['不存在'],'min_score':101}}).status_code==422

def test_filter_metadata_survives_review_without_claiming_data_verification(monkeypatch):
    c=client();site(monkeypatch)
    data=c.post('/api/discovery/scan',json={'feed_id':FEED,'use_ai':False,'filters':{'require_quantitative':True}}).json()
    assert data['added']==1
    item=c.get('/api/discovery/candidates').json()['items'][0]
    audit=item['record']['collectionFilter'];assert audit['strategy']=='go-global-discovery-v1' and audit['score']==100 and audit['numeric_clues']
    assert not item['model_used']
    body={'action':'publish','title':TITLE,'country':'泰国','industry':'新能源汽车','kind':'市场数据','published':'2026','summary':'人工核对摘要','period':'2026','scope':'测试数据，只用于隔离测试','confirmed':True}
    r=c.post('/api/discovery/candidates/'+item['url_key']+'/decision',json=body)
    assert r.status_code==200
    stored=c.get('/api/sources/'+r.json()['source_id']).json()
    assert stored['collectionFilter']==audit and stored['reviewStatus']=='已人工复核'
