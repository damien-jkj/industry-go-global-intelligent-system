from fastapi.testclient import TestClient
from app.main import app

def session(account):
    c=TestClient(app);r=c.post('/api/auth/login',json={'account':account,'password':'Demo123!'})
    assert r.status_code==200;c.headers['Authorization']='Bearer '+r.json()['token'];return c

def test_auth_roles_revocation_and_versions():
    guest=TestClient(app)
    assert guest.post('/api/compliance/screen',json={'country':'TH','industry':'新能源汽车','product':'car'}).status_code==401
    assert guest.post('/api/auth/login',json={'account':'admin','password':'wrong'}).status_code==401
    enterprise=session('enterprise');admin=session('admin');item=admin.get('/api/sources').json()['items'][0]
    body={'expected_version':1,'summary':item['summary'],'reviewStatus':'已人工复核'}
    assert enterprise.put('/api/sources/'+item['id'],json=body).status_code==403
    assert admin.put('/api/sources/'+item['id'],json=body).json()['version']==2
    assert admin.put('/api/sources/'+item['id'],json=body).status_code==409
    assert len(admin.get('/api/sources/'+item['id']+'/versions').json()['items'])==2
    assert TestClient(app).get('/api/sources/'+item['id']).json()['version']==2
    assert enterprise.post('/api/auth/logout').status_code==200
    assert enterprise.get('/api/auth/me').status_code==401

def test_model_requires_configuration_and_checks_citations(monkeypatch):
    c=session('analyst');item=c.get('/api/sources').json()['items'][0]
    c.put('/api/sources/'+item['id'],json={'expected_version':1,'summary':item['summary'],'reviewStatus':'已人工复核'})
    body={'country':item['country'],'industry':item['industry'],'question':item['summary']}
    assert c.post('/api/qa',json=body).status_code==503
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-test-key')
    import httpx,json
    def response(*args,**kwargs):
        return httpx.Response(200,request=httpx.Request('POST','https://example.test'),json={'choices':[{'message':{'content':json.dumps({'direct_answers':[{'text':'Synthetic test answer','source_ids':[item['id']]}],'analogies':[],'gaps':[]})}}]})
    monkeypatch.setattr('app.routes.httpx.post',response)
    assert c.post('/api/qa',json=body).json()['model_used'] is True
    def invalid(*args,**kwargs):
        return httpx.Response(200,request=httpx.Request('POST','https://example.test'),json={'choices':[{'message':{'content':json.dumps({'answer':'invalid','source_ids':['fabricated']})}}]})
    monkeypatch.setattr('app.routes.httpx.post',invalid)
    assert c.post('/api/qa',json=body).status_code==502
