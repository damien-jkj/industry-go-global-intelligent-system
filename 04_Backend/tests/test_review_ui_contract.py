from fastapi.testclient import TestClient
from app.main import app

def test_review_cors_and_blank_summary():
    c=TestClient(app)
    res=c.options('/api/sources/example',headers={'Origin':'http://localhost:5173','Access-Control-Request-Method':'PUT','Access-Control-Request-Headers':'authorization,content-type'})
    assert res.status_code==200 and 'PUT' in res.headers['access-control-allow-methods']
    token=c.post('/api/auth/login',json={'account':'admin','password':'Demo123!'}).json()['token']
    c.headers['Authorization']='Bearer '+token
    row=c.get('/api/sources').json()['items'][0]
    res=c.put('/api/sources/'+row['id'],json={'expected_version':row['version'],'summary':'   ','reviewStatus':'待人工复核'})
    assert res.status_code==422
