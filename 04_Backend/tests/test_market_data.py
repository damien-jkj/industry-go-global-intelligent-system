from fastapi.testclient import TestClient
from app.main import app
from app.qa_service import retrieve

def test_market_observations_survive_paging_and_have_provenance():
    client=TestClient(app);rows=[]
    page=0
    while True:
        page+=1
        data=client.get('/api/sources',params={'page_size':10,'page':page}).json()
        assert data['items']
        rows.extend(data['items'])
        if len(rows)>=data['total']:break
    assert len(rows)==data['total']==len({r['id'] for r in rows})
    assert all(r['industry']=='新能源汽车' for r in rows)
    market=[r for r in rows if r.get('observations')]
    assert market and all(r['url'].startswith('https://') and r['scope'] and r['location'] for r in market)
    thai=next(r for r in market if r['id']=='MARKET-IEA-TH-2025')
    assert any(m['value']==14 and m['unit']=='万辆' and m['period']=='2025' for m in thai['observations'])
    direct,_=retrieve('市场趋势','泰国','新能源汽车',market)
    assert thai['id'] in {r['id'] for r in direct}
