from test_academic import client
from app import qa_service

url='/api/decision/trade/'

def test_trade_version():
    c=client('enterprise')
    assert c.post(url+'sync').status_code==403
    d=c.get(url+'GBR/2025').json()
    assert len(d['months'])==12 and d['hhi'] and d['qty']==499533
    a=client()
    assert a.post(url+'sync').json()['added']>0
    assert a.post(url+'sync').json()['added']==0
    assert c.get(url+'GBR/2025').json()==dict(d,source='数据库')

def test_research(monkeypatch):
    c=client()
    def run(**kwargs):return c.post(url+'research',json=kwargs)
    d=run(question='推荐2025年欧洲进口增长的前3个市场').json()
    assert d['plan']['growing'] and d['plan']['region']=='欧洲'
    assert len(d['items'])==3 and len(d['weights'])==5
    assert all(x['best']<=x['rank']<=x['worst'] for x in d['items'])
    monkeypatch.setattr(qa_service,'model_status',lambda:dict(enabled=True,key_configured=True))
    monkeypatch.setattr(qa_service,'model_json',lambda *_:dict(limit=2))
    assert len(run(question='推荐两个',use_model=True).json()['items'])==2
    monkeypatch.setattr(qa_service,'model_json',lambda *_:dict(limit=100))
    assert run(question='推荐全部',use_model=True).status_code==422


def test_advice_requires_two_valid_responses(monkeypatch):
    import httpx,json
    c=client()
    def ask():return c.post(url+'advice',json={'question':'推荐5个欧洲市场，比较进口规模','run_id':'check'})
    monkeypatch.setenv('LLM_ENABLED','0')
    assert ask().status_code==503
    monkeypatch.setenv('LLM_ENABLED','1')
    monkeypatch.setenv('LLM_MODEL','deepseek-flash')
    monkeypatch.setenv('DEEPSEEK_API_KEY','mock')
    modes=[]
    def post(endpoint,**kwargs):
        payload=kwargs['json']
        modes.append(payload['thinking']['type'])
        message={}
        data={'region':'欧洲','limit':5,'tools':['forecast','origins','monthly']}
        if modes[-1]=='enabled':
            rows=json.loads(payload['messages'][-1]['content'])['items']
            data=dict(priority=rows[0]['code'],markets=[dict(code=r['code'],reason='市场有增长潜力',risk='基数影响',action='核实终端销量') for r in rows])
            if len(modes)>2:data['priority']='INVALID'
            message['reasoning_content']='never-forward'
        message['content']=json.dumps(data)
        return httpx.Response(200,request=httpx.Request('POST',endpoint),json={'choices':[{'message':message}]})
    monkeypatch.setattr(httpx,'post',post)
    response=ask()
    assert modes==['disabled','enabled']
    assert response.status_code==200 and 'never-forward' not in response.text
    assert response.json()['calls'][1]['thinking_confirmed']
    assert len(response.json()['direct_answers'])==5
    assert response.json()['study']['items'][0]['months']
    assert c.get('/api/decision/progress/check').json()['stage']
    assert not client('enterprise').get('/api/decision/progress/check').json()['stage']
    assert ask().status_code==502


def test_multi_question_advice(monkeypatch):
    from app import qa_service
    import json
    monkeypatch.setattr(qa_service,'model_status',lambda:dict(enabled=True,key_configured=True))
    def mock(messages,**kwargs):
        if not kwargs.get('thinking'):
            return dict(region='欧洲',limit=2)
        payload=json.loads(messages[-1]['content'])
        rows=payload['items']
        assert len(payload['questions'])==5 and len(rows)==5
        return dict(priority=rows[0]['code'],markets=[dict(code=r['code'],reason='规模较大',risk='增长波动',action='核实渠道') for r in rows],
                    answers=['建议调研 ['+rows[0]['code']+']','比较渠道','增长波动','来源变化','[XXX]'])
    monkeypatch.setattr(qa_service,'model_json',mock)
    response=client().post(url+'advice',json=dict(question='筛选出5个欧洲国家。预测需求。\n1. 优先进入哪些国家？为什么？\n2. 首期选两个？\n3. 哪些有风险？\n4. 份额变化？\n5. 如何分阶段？'))
    assert response.status_code==200
    data=response.json()
    pairs=data['question_answers']
    assert len(pairs)==5 and data['study']['items'][0]['name'] in pairs[0]['text']
    assert 'forecast' in data['tools'] and '未获得' in pairs[-1]['text']
