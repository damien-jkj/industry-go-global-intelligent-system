from test_academic import client,paper
from app import academic_service as svc
from app.market_agent import sensitivity


def test_agent_replans_once(monkeypatch):
    c=client()
    calls=[]
    def fetch(provider,q,params,page):
        calls.append(q)
        item=paper(len(calls))
        if len(calls)==2:
            item['abstract']='Thailand electric vehicle charging infrastructure survey of public chargers. '*4
        return [item],True
    monkeypatch.setattr(svc,'request_page',fetch)
    monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    payload=dict(countries=['泰国'],industry='新能源汽车',year=2025,country='泰国',field=2)
    assert c.post('/api/decision/collect',json=payload).status_code==202
    job=c.get('/api/academic/jobs').json()['items'][0]
    assert len(calls)==2 and calls[0]!=calls[1]
    assert job['status']=='completed'
    assert [s['added'] for s in job['body']['steps']]==[0,1]
    assert c.get('/api/academic/candidates').json()['total']==1


def test_batch_bounded(monkeypatch):
    c=client()
    monkeypatch.setattr(svc,'request_page',lambda *args:([],True))
    monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    c.post('/api/decision/collect',json=dict(countries=['泰国'],industry='新能源汽车',year=2025))
    steps=c.get('/api/academic/jobs').json()['items'][0]['body']['steps']
    assert len(steps)==6
    assert [s['field'] for s in steps[:3]]==[s['field'] for s in steps[3:]]
    assert all('官方统计' in s['decision'] for s in steps[3:])


def test_scale_flip_and_tie():
    assert sensitivity({'甲':[120,10],'乙':[30,60]})==[
        dict(start=0,end=45,leaders=['乙']),dict(start=50,end=50,leaders=['甲','乙']),
        dict(start=55,end=100,leaders=['甲'])]
    assert not sensitivity({'甲':[0,0]})
