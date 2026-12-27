import pytest
from app import statistics_agent as agent
from test_academic import client


def test_months():
    text='date,type,fuel,registrations\n2024-01-01,all_types,electric,200\n'
    text+=''.join(f'2024-{i:02}-01,car,electric,10\n' for i in range(1,13))
    assert agent.parse(3,text+'2025-01-01,car,electric,60\n')=={('MYS','2024'):120}
    with pytest.raises(ValueError):
        agent.parse(3,text+'2024-01-01,car,electric,10\n')


def test_sync(monkeypatch,tmp_path):
    payload=dict(countries=['柬埔寨'],industry='新能源汽车')
    url='/api/decision/statistics/0'
    def req(c):return c.post(url,json=payload)
    assert req(client('enterprise')).status_code==403
    c=client()
    def feed(v):
        monkeypatch.setattr(agent,'download',lambda k:'Entity,Code,Year,Electric cars sold\nCambodia,KHM,2010,'+str(v))
    feed(1)
    first=req(c).json()
    assert first['added']==1
    assert req(c).json()['added']==0
    feed(2)
    assert req(c).json()['conflicts']
    assert c.get('/api/sources/'+first['ids'][0]).json()['observations'][0]['value']==1
    feed('nan')
    assert req(c).status_code==502
    result=c.post('/api/decision/statistics/2',json=payload).json()
    assert result['added']==0 and result['absent']==['柬埔寨']
    monkeypatch.setattr(agent.extra,'DATA',tmp_path)
    assert c.post('/api/decision/statistics/2',json=payload).status_code==422
