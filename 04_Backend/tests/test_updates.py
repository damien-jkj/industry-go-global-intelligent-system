import json,time,pytest
from fastapi.testclient import TestClient
from sqlalchemy import select,update
from app.main import app
from app.database import engine,watches,candidates,sources
from app.refresh_service import valid_url,check_source,due_sources,ensure_watch

def prime(source_id):
    ensure_watch(source_id)
    with engine().begin() as c:c.execute(update(watches).where(watches.c.source_id==source_id).values(last_hash='synthetic_previous_hash'))

def client(role='admin'):
    c=TestClient(app);token=c.post('/api/auth/login',json={'account':role,'password':'Demo123!'}).json()['token'];c.headers['Authorization']='Bearer '+token;return c

def test_admin_permissions_and_scheduled_claim(monkeypatch):
    assert client('enterprise').get('/api/updates/jobs').status_code==403
    c=client();row=c.get('/api/updates/sources').json()['items'][0];prime(row['id'])
    assert c.put('/api/updates/sources/'+row['id']+'/schedule',json={'enabled':True,'interval_hours':1}).status_code==422
    c.put('/api/updates/sources/'+row['id']+'/schedule',json={'enabled':True,'interval_hours':24})
    assert row['id'] in due_sources()
    monkeypatch.setattr('app.refresh_service.fetch_text',lambda url:('Original text snapshot '*20,url))
    assert check_source(row['id'],'scheduler',False,scheduled=True)['status']=='candidate'
    assert check_source(row['id'],'scheduler',False,scheduled=True)['status']=='busy'

def test_candidates_unchanged_publish_history_and_failure(monkeypatch):
    c=client();row=c.get('/api/updates/sources').json()['items'][0];prime(row['id'])
    monkeypatch.setattr('app.refresh_service.fetch_text',lambda url:('Official source snapshot '*20,url))
    monkeypatch.setattr('app.refresh_service.make_summary',lambda text,url,context=None:('AI extracted summary',True,'Synthetic AI test'))
    result=c.post('/api/updates/check',json={'source_id':row['id'],'use_ai':True}).json()
    assert result['status']=='candidate'
    assert c.get('/api/sources/'+row['id']).json()['version']==1
    candidate=c.get('/api/updates/candidates').json()['items'][0]
    assert candidate['model_used']==1
    assert c.post('/api/updates/check',json={'source_id':row['id']}).json()['status']=='unchanged'
    assert len(c.get('/api/updates/candidates').json()['items'])==1
    payload={'action':'publish','summary':'Reviewed new summary','period':'Reviewed period','scope':'Reviewed conditions'}
    assert c.post('/api/updates/candidates/'+candidate['id']+'/decision',json=payload).status_code==200
    updated=c.get('/api/sources/'+row['id']).json();assert updated['version']==2 and updated['summary']==payload['summary']
    assert len(c.get('/api/sources/'+row['id']+'/versions').json()['items'])==2
    assert c.post('/api/updates/candidates/'+candidate['id']+'/decision',json=payload).status_code==409
    def fail(url):raise RuntimeError('synthetic fetch failure')
    monkeypatch.setattr('app.refresh_service.fetch_text',fail)
    assert c.post('/api/updates/check',json={'source_id':row['id']}).json()['status']=='failed'
    assert c.get('/api/sources/'+row['id']).json()['version']==2
    assert c.get('/api/updates/jobs').json()['items'][0]['status']=='failed'

def test_conflict_reject_and_no_model_fallback(monkeypatch):
    c=client();row=c.get('/api/updates/sources').json()['items'][0];prime(row['id'])
    monkeypatch.setattr('app.refresh_service.fetch_text',lambda url:('New official text '*30,url))
    result=c.post('/api/updates/check',json={'source_id':row['id'],'use_ai':True}).json()
    candidate=c.get('/api/updates/candidates').json()['items'][0];assert not candidate['model_used'] and candidate['summary']==''
    c.put('/api/sources/'+row['id'],json={'expected_version':1,'summary':'Other reviewer update','reviewStatus':'待人工复核'})
    assert c.post('/api/updates/candidates/'+candidate['id']+'/decision',json={'action':'publish','summary':'Changed','period':'period','scope':'scope'}).status_code==409
    assert c.post('/api/updates/candidates/'+candidate['id']+'/decision',json={'action':'reject'}).status_code==200
    assert c.get('/api/sources/'+row['id']).json()['summary']=='Other reviewer update'

@pytest.mark.parametrize('url',['http://www.trade.gov/','https://127.0.0.1/','https://www.trade.gov.attacker.test/','https://user:pass@www.trade.gov/','https://www.trade.gov:8443/'])
def test_fetch_target_allowlist(url):
    with pytest.raises(ValueError):valid_url(url)

def test_first_check_is_baseline_not_duplicate_candidate(monkeypatch):
    c=client();row=c.get('/api/updates/sources').json()['items'][0]
    content=['Initial official page '*20]
    monkeypatch.setattr('app.refresh_service.fetch_text',lambda url:(content[0],url))
    calls=[]
    def summary(text,url,context=None):
        calls.append(context);return 'Topic-specific changed summary',True,'test'
    monkeypatch.setattr('app.refresh_service.make_summary',summary)
    first=c.post('/api/updates/check',json={'source_id':row['id']}).json()
    assert first['status']=='baseline' and not calls
    assert c.get('/api/updates/candidates').json()['items']==[]
    assert c.post('/api/updates/check',json={'source_id':row['id']}).json()['status']=='unchanged'
    content[0]+=' Material change'
    assert c.post('/api/updates/check',json={'source_id':row['id']}).json()['status']=='candidate'
    assert calls[0]['title']==row['title'] and calls[0]['country']==row['country']
    assert c.post('/api/updates/check',json={'source_id':row['id']}).json()['status']=='unchanged'
    assert len(c.get('/api/updates/candidates').json()['items'])==1
    assert c.get('/api/sources/'+row['id']).json()['version']==1
