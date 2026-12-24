from app.market_agent import reconcile,rank,research
from test_academic import client


def test_mirrors_and_conflicts():
    def point(origin,value,q=''):
        return dict(id=origin,origin=origin,value=value,qualifier=q)
    r=reconcile([point('A',140000,'约'),point('A',138000)])
    assert r['count']==1 and r['value']==138000
    r=reconcile([point('A',100),point('B',101),point('C',250)])
    assert r['conflict'] and r['value'] is None and r['outliers']==['C']


def test_preferences():
    m={'A':[100,-2],'B':[10,30]}
    assert rank(m,[90,10])[0][0]['country']=='A'
    assert rank(m,[10,90])[0][0]['country']=='B'
    assert rank({'A':[1,2],'B':[1,2]},[1,1])==([],[])


def test_real_research():
    c=client('enterprise')
    payload=dict(countries=['泰国','新加坡'],industry='新能源汽车',year=2025)
    r=c.post('/api/decision/research',json=payload).json()
    assert len(r['ranking'])==2 and r['markets'][0]['cells'][0]['value']==138000
    assert c.post('/api/decision/collect',json=dict(payload,country='泰国',field=0)).status_code==403
    assert not c.post('/api/decision/research',json=dict(payload,include_pending=False)).json()['ranking']


def test_no_base():
    assert not research([],['泰国'],2025,[50,50])['ranking']


def test_collect(monkeypatch):
    from app import academic_service
    calls=[]
    monkeypatch.setattr(academic_service,'create_job',lambda provider,actor,params:calls.append(params) or 'job')
    monkeypatch.setattr(academic_service,'run_job',lambda job:None)
    payload=dict(countries=['泰国'],country='泰国',field=2,industry='新能源汽车',year=2025)
    assert client('admin').post('/api/decision/collect',json=payload).status_code==202
    assert calls[0]['countries']==['泰国'] and not calls[0]['auto_review']
    payload.pop('country')
    payload.pop('field')
    assert client('admin').post('/api/decision/collect',json=payload).status_code==202
    queries=academic_service.search_queries(calls[-1])
    assert len(queries)==3 and all('2025' in q[-1] for q in queries)
