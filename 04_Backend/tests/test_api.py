from pathlib import Path
import json
SEED_TOTAL=sum(r['industry']=='新能源汽车' for r in json.loads((Path(__file__).resolve().parents[1]/'data/sources.json').read_text(encoding='utf-8-sig')))
from fastapi.testclient import TestClient
from app.main import app
client=TestClient(app)
import pytest
@pytest.fixture(autouse=True)
def login_client(isolated_db):
    token=client.post('/api/auth/login',json={'account':'enterprise','password':'Demo123!'}).json()['token']
    client.headers['Authorization']='Bearer '+token
def test_sources_search_and_pagination():
    result=client.get('/api/sources',params={'page_size':1}).json()
    assert result['total']==SEED_TOTAL and len(result['items'])==1
    assert client.get('/api/sources',params={'curation':'manual'}).json()['total']==0
    assert client.get('/api/sources',params={'q':'NO_MATCH_ABC'}).json()['total']==0
    assert client.get('/api/sources',params={'page':0}).status_code==422

def test_source_identity():
    item=client.get('/api/sources').json()['items'][0]
    assert client.get('/api/sources/'+item['id']).json()==item
    assert client.get('/api/sources/missing').status_code==404

def test_country_industry_evidence_is_not_product_approval():
    item=client.get('/api/sources').json()['items'][0]
    result=client.post('/api/compliance/screen',json={'country':item['country'],'industry':item['industry'],'product':'vehicle'}).json()
    assert result['status']=='needs_verification' and result['evidence']
    assert result['tariff_rate'] is None and result['eligibility'] is None and not result['product_match_verified']

def test_empty_country_and_invalid_hs():
    body={'country':'not-covered','industry':'新能源汽车','product':'vehicle'}
    result=client.post('/api/compliance/screen',json=body).json()
    assert result['status']=='no_evidence' and result['evidence']==[]
    assert client.post('/api/compliance/screen',json={**body,'hs':'123'}).status_code==422

def test_unconfigured_qa_is_explicit_failure():
    assert client.post('/api/qa',json={'question':'test','country':'unknown','industry':'新能源汽车'}).status_code==503
