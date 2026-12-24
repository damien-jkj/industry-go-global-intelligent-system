"""Product scope across API, persisted schedules, queues and historical storage."""
import json,time
import pytest
from sqlalchemy import insert,select,update
from app.database import engine,sources,academic_configs,discoveries,watches
from app import academic_service as svc
from app.academic_review import create_review_job
from app.refresh_service import due_sources
from app.store import read_sources
from test_academic import client,paper,prepare

@pytest.mark.parametrize('industry',['跨境电商','综合市场'])
def test_retired_industries_rejected_at_every_public_entry(industry):
    c=client()
    assert c.get('/api/sources',params={'industry':industry}).status_code==422
    assert c.post('/api/qa',json={'country':'泰国','industry':industry,'question':'市场需求'}).status_code==422
    assert c.post('/api/decision/scan',json={'countries':['泰国'],'industry':industry}).status_code==422
    assert c.post('/api/decision/analyze',json={'country':'泰国','industry':industry}).status_code==422
    assert c.post('/api/compliance/screen',json={'country':'泰国','industry':industry,'product':'sample'}).status_code==422
    assert c.put('/api/academic/providers/crossref/config',json={'search':{**svc.DEFAULT,'industries':[industry]}}).status_code==422
    assert c.post('/api/discovery/scan',json={'feed_id':'discovery:iea-reports','filters':{'industries':[industry]}}).status_code==422

def test_historical_records_remain_stored_but_not_visible_or_scheduled():
    c=client();historical={'id':'ARCHIVED-EC','industry':'跨境电商','country':'泰国','title':'Historical source','url':'https://example.invalid/archive'}
    with engine().begin() as db:
        db.execute(insert(sources).values(id=historical['id'],version=3,body=json.dumps(historical)))
        db.execute(insert(watches).values(source_id=historical['id'],enabled=1,interval_hours=24,next_due=0,lease_until=0))
    assert all(r['industry']=='新能源汽车' for r in read_sources())
    assert c.get('/api/sources/ARCHIVED-EC').status_code==404
    assert historical['id'] not in due_sources()
    with engine().connect() as db:
        row=db.execute(select(sources).where(sources.c.id==historical['id'])).mappings().one()
    assert row['version']==3 and json.loads(row['body'])==historical

def test_legacy_schedule_is_normalized_without_losing_research_directions():
    client();svc.save_config('crossref',svc.DEFAULT)
    old={**svc.DEFAULT,'industries':['跨境电商','综合市场'],'research_directions':['市场趋势与预测']}
    with engine().begin() as db:db.execute(update(academic_configs).where(academic_configs.c.provider=='crossref').values(body=json.dumps(old)))
    config=svc.config('crossref')
    assert config['industries']==['新能源汽车']
    assert config['research_directions']==['市场趋势与预测']
    assert all('electric vehicle' in query for *_,query in svc.search_queries(config))

def test_legacy_candidates_filtered_before_pagination_and_paid_review(monkeypatch):
    c=client();prepare(monkeypatch,items=[paper(9001)],auto_review=False)
    candidate=c.get('/api/academic/candidates').json()['items'][0]
    record={**candidate['record'],'industries':['跨境电商']}
    # Escaped Unicode JSON is also common in existing databases.
    with engine().begin() as db:
        db.execute(update(discoveries).where(discoveries.c.url_key==candidate['url_key']).values(record=json.dumps(record)))
    assert c.get('/api/academic/candidates').json()['total']==0
    job=create_review_job('admin',force=True)
    from app.database import academic_jobs
    with engine().connect() as db:body=json.loads(db.execute(select(academic_jobs.c.body).where(academic_jobs.c.id==job)).scalar_one())
    assert body['keys']==[]
    assert c.post('/api/academic/candidates/'+candidate['url_key']+'/summarize').status_code==422
    with engine().connect() as db:assert db.execute(select(discoveries.c.status).where(discoveries.c.url_key==candidate['url_key'])).scalar_one()=='pending'

def test_collection_rejects_unrelated_market_papers(monkeypatch):
    c=client();unrelated=paper(9002)
    unrelated.update(title='Thailand online retail market growth',abstract='Thailand e-commerce consumer shopping demand and market growth. '*10)
    result,_=prepare(monkeypatch,items=[unrelated],auto_review=False)
    assert result['counts']['added']==0 and result['counts']['irrelevant']>0
    assert c.get('/api/academic/candidates').json()['total']==0
