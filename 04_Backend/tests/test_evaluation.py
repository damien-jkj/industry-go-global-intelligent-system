from test_academic_review import seed,model,payload
from test_academic import client
from app.evaluation import replay,V4,V5,V6,vetoed


def test_eval(monkeypatch):
    c,item=seed(monkeypatch)
    model(monkeypatch,payload())
    c.post('/api/academic/review',json={'limit':1})
    path='/api/evaluation'
    params={'version':V4}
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
    t=replay(rows,V5)['thresholds']
    assert t[4]['TP']==1 and t[4]['FN']==1 and t[5]['TP']==0



def test_version_rules_and_vetoes():
    def row(i,score,**kw):
        a=dict(id=str(i),score=score,label=1,decision='manual_required',parts={},**kw)
        return dict(a,blocked=vetoed(a,V6))
    rows=[row(1,64.99),row(2,65,threshold=70),
          row(3,94,blocks=['模型分差过大']),row(4,89,reason='正式资料库已存在相同 DOI 或网址，转人工核对')]
    result=replay(rows,V6)
    assert result['actual']['TP']==0
    assert [r['TP'] for r in result['thresholds'][:5]]==[2,2,2,1,0]
    for version,score,expected in [(V4,60,0),(V5,70,1),(V6,65,1)]:
        p=dict(rows[0],score=score,blocked=False,parts={'a':dict(value=score,weight=1),
                                                      'b':dict(value=score,weight=1)})
        assert replay([p],version)['ablation'][0]['TP']==expected
    p['parts'].pop('a')
    assert replay([p],V6)['ablation']==[]


def test_v6_mock_blind_review(monkeypatch):
    import httpx,json
    from app import academic_review as review
    c,_=seed(monkeypatch)
    path='/api/evaluation'
    empty=c.get(path).json()
    assert empty==dict(version=V6,threshold=65,inclusive=True,pending=[],completed=[],result=None)
    assert c.get(path,params={'version':'unknown'}).status_code==422
    monkeypatch.setattr(review,'V5',True)
    monkeypatch.setattr(review,'VERSION',V6)
    monkeypatch.setattr(review,'THRESHOLD',65)
    for name in ('LLM_ENABLED','DEEPSEEK_API_KEY','DASHSCOPE_API_KEY'):
        monkeypatch.setenv(name,'1')
    def respond(url,**kw):
        value=payload()
        if 'enable_thinking' in kw['json']:
            value=dict(relevance=95,fidelity=95,quote='vehicle buyers in Thailand',risk=True,reason='risk')
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),
            json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(value)}}]})
    monkeypatch.setattr(httpx,'post',respond)
    assert c.post('/api/academic/review',json={'limit':1}).status_code==202
    key,=c.get(path).json()['pending']
    url=path+'/paper/'+key
    params={'version':V6}
    assert c.get(url,params={'version':V5}).status_code==409
    blind=c.get(url,params=params).json()
    assert blind['summary'] and not {'score','decision','blocks','reason'} & blind.keys()
    assert client('enterprise').post(url,params=params,json={'label':1}).status_code==403
    assert c.post(url,params=params,json={'label':0}).status_code==200
    x=c.get(path).json()
    assert x['completed'][0]['blocked'] and not x['pending']
    assert x['result']['actual']['TN']==1
    assert all(r['TN']==1 for r in x['result']['thresholds']+x['result']['ablation'])
    assert c.get(path,params={'version':V5}).json()['completed']==[]
