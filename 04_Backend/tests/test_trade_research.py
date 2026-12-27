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
    assert response.json()["recommendations"]==[]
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
                    answers=['建议调研 ['+rows[0]['code']+']','比较渠道','[ZZZ]','来源变化','[XXX]'])
    monkeypatch.setattr(qa_service,'model_json',mock)
    response=client().post(url+'advice',json=dict(question='筛选出5个欧洲国家。预测需求。\n1. 优先进入哪些国家？为什么？\n2. 首期选两个？\n3. 哪些有风险？\n4. 份额变化？\n5. 如何分阶段？'))
    assert response.status_code==200
    data=response.json()
    pairs=data['question_answers']
    assert len(pairs)==5 and data['study']['items'][0]['name'] in pairs[0]['text']
    assert 'forecast' in data['tools'] and '未获得' in pairs[-1]['text']
    assert '增长波动' in pairs[2]['text'] and 'ZZZ' not in pairs[2]['text']


def test_advice_code_formats_and_validation():
    import pytest
    from app.trade_research import _validate_analysis
    def item(code):
        return dict(code=code,reason='规模较大',risk='增长波动',action='核实渠道')
    codes={'SVK','MDA'}
    rows=[item(' svk '),item('[MDA]')]
    ok=dict(priority='[svk]',markets=rows)
    result,notes=_validate_analysis(ok,codes)
    assert result.priority=='SVK' and set(notes)==codes
    for reason,change in [
        ('schema',dict(extra='unexpected')),
        ('candidates',dict(markets=[item('SVK'),item('[svk]')])),
        ('candidates',dict(markets=[item('SVK'),item('USA')])),
        ('candidates',dict(markets=[item('MDA')])),
        ('priority',dict(priority='[USA]')),
        ('numbers',dict(markets=[dict(item('SVK'),risk='增长率99%'),item('MDA')]))
    ]:
        with pytest.raises(ValueError,match=reason):
            _validate_analysis({**ok,**change},codes)


def test_invalid_analysis_preserves_local_study_only(monkeypatch):
    from fastapi import HTTPException
    c=client('enterprise')
    monkeypatch.setattr(qa_service,'model_status',lambda:dict(enabled=True,key_configured=True))
    baseline=c.post(url+'research',json={'region':'欧洲','limit':3}).json()
    payload=dict(scope=baseline['plan'],version=baseline['version'],question='根据预测优先研究哪个市场？')
    def mock(messages,**kwargs):
        if not kwargs.get('thinking'):
            return dict(region='欧洲')
        if timeout:
            raise HTTPException(504,{'code':'MODEL_TIMEOUT'})
        return dict(priority='bad',markets=[],private_model_text='never forward')
    monkeypatch.setattr(qa_service,'model_json',mock)
    for timeout in [False,True]:
        response=c.post(url+'advice',json=payload)
        assert response.status_code==(504 if timeout else 502)
        detail=response.json()['detail']
        assert detail['stage']=='市场解读' and 'never forward' not in response.text
        assert [x['code'] for x in detail['study']['items']]==[x['code'] for x in baseline['items']]
        assert detail['study']['version']==baseline['version']
        if not timeout:assert detail['reason']=='schema'
    stale=c.post(url+'advice',json={**payload,'version':'stale'})
    assert stale.status_code==409 and 'study' not in stale.json()['detail']


def test_multi_market_references_require_known_codes():
    from app.trade_research import _resolve_answer
    candidates={'SVK':'斯洛伐克','MDA':'摩尔多瓦'}
    assert _resolve_answer('[svk, MDA]需复核',candidates)=='斯洛伐克、摩尔多瓦需复核'
    assert _resolve_answer('[ SVK ]与[MDA]',candidates)=='斯洛伐克与摩尔多瓦'
    for text in ['[USA]', '[SVK,xxx]', '[SVK', '[SVK]和[未知市场]']:
        assert not _resolve_answer(text,candidates)


def test_market_comparison_and_actions_are_separate(monkeypatch):
    import json
    c=client('enterprise')
    monkeypatch.setattr(qa_service,'model_status',lambda:dict(enabled=True,key_configured=True))
    def mock(messages,**kwargs):
        if not kwargs.get('thinking'):
            return dict(region='欧洲',limit=5)
        payload=json.loads(messages[-1]['content'])
        items=payload['items']
        notes=[dict(code=r['code'],reason='历史增速较高',risk='规模较小') for r in items]
        if '下一步' in payload['question']:
            assert 'action 字段' in messages[0]['content']
            notes[1]['action']='用当地经销商的采购意向判断首批规模'
        else:
            assert 'action 字段' not in messages[0]['content']
        return dict(priority=notes[1]['code'],markets=notes)
    monkeypatch.setattr(qa_service,'model_json',mock)
    question='推荐 5 个欧洲市场，比较进口规模和增长潜力'
    data=c.post(url+'advice',json=dict(question=question)).json()
    study=data['study']
    assert not data['recommendations']
    assert all('同比' in item['text'] for item in data['direct_answers'])
    assert study['comparison']==data['assessment']['conclusion']
    assert study['comparison']==c.post(url+'research',json=dict(question=question)).json()['comparison']
    follow=c.post(url+'advice',json=dict(question='针对这批候选市场，下一步怎么做？',
        scope=study['plan'],version=study['version'])).json()
    assert len(follow['recommendations'])==1
    assert follow['recommendations'][0]['text'].startswith(study['items'][1]['name'])
    assert follow['study']['comparison']==study['comparison']


def test_comparison_uses_observations_and_handles_empty_and_negative_growth():
    from app.trade_research import candidate_comparison,wants_action
    a=dict(name='甲',total=8e8,growth=.05,cagr=-.02)
    b=dict(name='乙',total=4e7,growth=-.057,cagr=.27)
    summary=candidate_comparison([b,a],2025)
    assert '甲进口额最大' in summary and '乙近三年复合增速最高' in summary
    assert '同比下降 5.7%' in summary and '年均增长 27.0%' in summary
    assert '仍未实现增长' in candidate_comparison([a,dict(b,cagr=-.1)],2025)
    assert '同比' in candidate_comparison([a],2025)
    assert not candidate_comparison([],2025)
    assert wants_action('推荐市场并说明进入策略')
    assert not wants_action('推荐欧洲市场，不需要行动建议')
    assert not wants_action('哪些市场值得优先进入？')
