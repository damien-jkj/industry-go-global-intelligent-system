import json,time
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,update
from app.main import app
from app import academic_service as svc
from app.database import engine,discoveries,watches


def client(role='admin'):
    c=TestClient(app);token=c.post('/api/auth/login',json={'account':role,'password':'Demo123!'}).json()['token'];c.headers['Authorization']='Bearer '+token;return c

def paper(number,abstract=True):
    return {'title':f'Thailand electric vehicle consumer research {number}','doi':f'10.1234/test-{number}','url':f'https://doi.org/10.1234/test-{number}','abstract':('Thailand electric vehicle consumer survey investigates logistics and vehicle purchasing preferences. '*5) if abstract else '', 'published':'2025-06-01','authors':['Test Author'],'journal':'Test Journal','publisher':'Test Publisher','index_id':str(number),'cited_by':1,'integrity_flag':False,'provider':'crossref'}

def settings(**kwargs):
    return {**svc.DEFAULT,'countries':['泰国'],'industries':['新能源汽车'],'limit':100,'use_ai':False,**kwargs}

def prepare(monkeypatch,provider='crossref',items=None,**kwargs):
    monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    monkeypatch.setattr(svc,'request_page',lambda *args:(items if items is not None else [paper(1)],True))
    svc.save_config(provider,settings(**kwargs))
    job=svc.create_job(provider,'admin');return svc.run_job(job),job


def test_academic_permissions_and_validated_configuration():
    assert client('enterprise').get('/api/academic/providers').status_code==403
    c=client();data=c.get('/api/academic/providers').json()
    assert {p['id'] for p in data['items']}=={'crossref','openalex','semanticscholar','arxiv','datacite','europepmc'}
    assert 'OPENALEX_API_KEY' not in json.dumps(data)
    assert c.put('/api/academic/providers/crossref/config',json={'search':settings(from_year=2025,until_year=2020)}).status_code==422
    assert c.put('/api/academic/providers/crossref/config',json={'search':settings(limit=201)}).status_code==422
    assert c.post('/api/academic/providers/evil/scan').status_code==404


def test_background_scan_and_provider_doi_dedup(monkeypatch):
    c=client();monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    monkeypatch.setattr(svc,'request_page',lambda *args:([paper(1)],True))
    assert c.put('/api/academic/providers/crossref/config',json={'search':settings()}).status_code==200
    assert c.post('/api/academic/providers/crossref/scan').status_code==202
    rows=c.get('/api/academic/candidates').json();assert rows['total']==1
    first=rows['items'][0]
    assert first['record']['research']['journal']=='Test Journal'
    assert first['record']['research']['evidenceLevel']=='abstract_only'
    assert first['summary']=='' and not first['model_used']
    result,_=prepare(monkeypatch,'openalex')
    assert result['counts']['duplicates']==1 and result['counts']['added']==0
    assert c.get('/api/discovery/candidates').json()['items']==[]
    assert c.get('/api/academic/jobs').json()['items'][0]['status']=='completed'


def test_metadata_only_cannot_be_published_without_source_excerpt(monkeypatch):
    c=client();prepare(monkeypatch,items=[paper(2,False)],require_abstract=False)
    item=c.get('/api/academic/candidates').json()['items'][0]
    payload={'action':'publish','title':item['record']['title'],'country':'泰国','industry':'新能源汽车','kind':'市场数据','published':'2025','summary':'Human reviewed summary','period':'Data period not reported','scope':'Sample limitations pending','confirmed':True}
    path='/api/discovery/candidates/'+item['url_key']+'/decision'
    assert c.post(path,json=payload).status_code==422
    payload['verified_excerpt']='Original excerpt independently reviewed by the reviewer. '*4
    result=c.post(path,json=payload);assert result.status_code==200
    stored=c.get('/api/sources/'+result.json()['source_id']).json()
    assert stored['kind']=='学术研究与行业调查'  # Cannot relabel academic data as policy/official statistics.
    assert stored['research']['evidenceLevel']=='reviewed_excerpt'
    assert stored['research']['doi']=='10.1234/test-2'
    assert 'snapshotHash' not in stored


def test_regional_research_publication_preserves_scope(monkeypatch):
    c=client();prepare(monkeypatch)
    item=c.get('/api/academic/candidates').json()['items'][0]
    payload={'action':'publish','title':item['record']['title'],'country':'区域研究','industry':'新能源汽车','published':'2025','summary':'Reviewed multi-country context','period':'Study year unknown','scope':'Not national totals','confirmed':True}
    result=c.post('/api/discovery/candidates/'+item['url_key']+'/decision',json=payload)
    assert result.status_code==200
    stored=c.get('/api/sources/'+result.json()['source_id']).json()
    assert stored['applicableCountries']==['泰国'] and stored['research']['authors']==['Test Author']


def test_paging_supports_more_than_one_hundred_and_candidate_pagination(monkeypatch):
    c=client();monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    def page(provider,query,params,index):return [paper(index*50+i) for i in range(50)],False
    monkeypatch.setattr(svc,'request_page',page)
    svc.save_config('crossref',settings())
    for _ in range(3):assert svc.run_job(svc.create_job('crossref','admin'))['counts']['added']==50
    assert c.get('/api/academic/candidates').json()['total']==150
    assert len(c.get('/api/academic/candidates',params={'page':8}).json()['items'])==10
    assert c.get('/api/academic/candidates',params={'page_size':101}).status_code==422


def test_index_normalisation_reconstructs_abstract_and_rejects_non_articles():
    row={'id':'https://openalex.org/W123','type':'article','display_name':'Thailand electric vehicle adoption','doi':'https://doi.org/10.1234/ABC','publication_date':'2025-01-01','abstract_inverted_index':{'Thailand':[0],'survey':[1],'data':[2]},'primary_location':{'source':{'display_name':'Journal','host_organization_name':'Publisher'}},'authorships':[]}
    item=svc.normalise('openalex',row)
    assert item['doi']=='10.1234/abc' and item['abstract']=='Thailand survey data'
    assert svc.normalise('openalex',{**row,'type':'dataset'}) is None
    cross={'type':'journal-article','DOI':'10.1234/ABC','title':['Thailand ecommerce survey'],'published':{'date-parts':[[2025,2]]},'abstract':'<jats:p>Sample <b>data</b></jats:p>'}
    assert svc.normalise('crossref',cross)['abstract']=='Sample data'


def test_rate_limit_failure_and_lease_prevent_duplicate_tasks(monkeypatch):
    c=client();svc.save_config('crossref',settings());job=svc.create_job('crossref','admin')
    assert svc.create_job('crossref','other') is None
    def fail(*args):raise svc.AcademicError('CROSSREF_RATE_LIMITED_RETRY_LATER')
    monkeypatch.setattr(svc,'request_page',fail)
    result=svc.run_job(job)
    assert result['status']=='failed' and result['notes']==['CROSSREF_RATE_LIMITED_RETRY_LATER']
    assert svc.create_job('crossref','retry') is not None


def test_ai_summary_limit_and_no_abstract_fabrication(monkeypatch):
    c=client();calls=[]
    def summary(*args):calls.append(1);return 'Provisional AI research summary',True,'test'
    monkeypatch.setattr(svc,'make_summary',summary)
    result,_=prepare(monkeypatch,items=[paper(i) for i in range(4)],use_ai=True,ai_limit=2)
    assert len(calls)==2 and result['counts']['ai_used']==2
    assert c.get('/api/academic/candidates').json()['total']==4


def test_scheduled_academic_claim_and_saved_settings(monkeypatch):
    c=client();monkeypatch.setattr(svc.time,'sleep',lambda _:None);monkeypatch.setattr(svc,'request_page',lambda *args:([paper(99)],True))
    assert c.put('/api/academic/providers/crossref/config',json={'search':settings(limit=20),'enabled':True,'interval_hours':24}).status_code==200
    job=svc.create_job('crossref','scheduler',scheduled=True)
    assert job and svc.run_job(job)['params']['limit']==20
    assert svc.create_job('crossref','scheduler',scheduled=True) is None


def test_failed_ai_attempts_are_bounded(monkeypatch):
    client();calls=[]
    def fail(*args):calls.append(1);raise RuntimeError('synthetic provider failure')
    monkeypatch.setattr(svc,'make_summary',fail)
    result,_=prepare(monkeypatch,items=[paper(i) for i in range(8)],use_ai=True,ai_limit=2)
    assert len(calls)==2 and result['counts']['ai_attempts']==2 and result['counts']['ai_used']==0
    assert result['counts']['added']==8


def test_candidate_pagination_sorts_keys_before_loading_large_payloads(monkeypatch):
    from sqlalchemy import event
    c=client();prepare(monkeypatch,items=[paper(n) for n in range(21)])
    with engine().begin() as connection:
        connection.execute(update(discoveries).values(created=123,body_text='large abstract '*2000))
    statements=[]
    def capture(conn,cursor,statement,parameters,context,executemany):statements.append(statement)
    event.listen(engine(),'before_cursor_execute',capture)
    try:
        pages=[c.get('/api/academic/candidates',params={'page':n,'page_size':10}).json() for n in range(1,5)]
    finally:event.remove(engine(),'before_cursor_execute',capture)
    assert [len(p['items']) for p in pages]==[10,10,1,0]
    keys=[r['url_key'] for p in pages for r in p['items']]
    assert len(set(keys))==21 and keys==sorted(keys,reverse=True)
    assert all(p['total']==21 for p in pages)
    sorts=[sql for sql in statements if 'FROM discovered_documents' in sql and 'ORDER BY' in sql]
    assert sorts and all('body_text' not in sql.split('FROM')[0] and 'record' not in sql.split('FROM')[0] for sql in sorts)


def test_scan_budget_ignores_rounded_database_creation_time(monkeypatch):
    from app.database import academic_jobs
    c=client();svc.save_config('crossref',settings(auto_review=False))
    monkeypatch.setattr(svc,'request_page',lambda *args:([paper(987)],True))
    monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    job=svc.create_job('crossref','admin')
    with engine().begin() as conn:
        conn.execute(update(academic_jobs).where(academic_jobs.c.id==job).values(created=time.time()-10000))
    result=svc.run_job(job)
    assert result['counts']['added']==1
