from test_academic_review import seed,model,payload
from test_academic import client
from app.evaluation import replay,versions


def test_eval(monkeypatch):
    c,item=seed(monkeypatch)
    model(monkeypatch,payload())
    c.post('/api/academic/review',json={'limit':1})
    path='/api/evaluation'
    params={'version':versions[1]}
    assert client('enterprise').get(path).status_code==403
    x=c.get(path,params=params).json()
    assert x['result'] is None
    url=path+'/paper/'+x['pending'][0]
    blind=c.get(url,params=params).json()
    assert blind['summary'] and 'score' not in blind and 'decision' not in blind
    assert c.post(url,params=params,json={'label':2}).status_code==422
    assert c.post(url,params=params,json={'label':0}).status_code==200
    assert c.post(url,params=params,json={'label':1}).status_code==409
    result=c.get(path,params=params).json()['result']
    assert result['actual']['FP']==1 and len(result['ablation'])==5


def test_replay():
    rows=[dict(id=str(i),label=1,decision='manual_required' if i else 'auto_publish',
               score=70,blocked=bool(i),parts={}) for i in range(2)]
    t=replay(rows,versions[0])['thresholds']
    assert t[4]['TP']==1 and t[4]['FN']==1 and t[5]['TP']==0

