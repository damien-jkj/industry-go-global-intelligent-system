import json
import httpx
from app import academic_review as review, extra_feeds, local_rank
from app.statistics_agent import save
from app.market_agent import research
from test_academic_review import seed,payload


def test_retry(monkeypatch):
    c,item=seed(monkeypatch)
    for key in ('DEEPSEEK_API_KEY','QWEN_API_KEY','LLM_ENABLED'):
        monkeypatch.setenv(key,'1')
    monkeypatch.setattr(review,'V5',True)
    monkeypatch.setattr(review,'VERSION','academic-admission-v6')
    calls=[]
    def answer(url,**kw):
        second='enable_thinking' in kw['json']
        calls.append(second)
        req=httpx.Request('POST',url)
        if len(calls)==2:return httpx.Response(429,request=req)
        body=dict(relevance=99,fidelity=99,quote='vehicle buyers in Thailand',risk=False,reason='ok') if second else payload()
        return httpx.Response(200,request=req,json={'choices':[{'finish_reason':'stop','message':{'content':json.dumps(body)}}]})
    monkeypatch.setattr(httpx,'post',answer)
    assert c.post('/api/academic/review',json={'limit':1}).status_code==202
    r=c.get('/api/academic/candidates').json()['items'][0]['record']['aiReview']
    assert r['retryStage']=='qwen' and '429' in r['reason'] and r['score'] is None
    from app.database import engine,discoveries
    from sqlalchemy import insert
    old={k:v for k,v in item.items() if k in discoveries.c}
    old.update(body_hash='prior',url='https://old.invalid',url_key='old-key',created=item['created']-100,record=json.dumps(dict(item['record'],aiReview={'algorithm':'v5','score':None})))
    with engine().begin() as db:db.execute(insert(discoveries).values(**old))
    assert c.post('/api/academic/review',json={'retry_only':True,'limit':1}).status_code==202
    assert calls==[False,True,True]
    assert [r['url_key'] for r in c.get('/api/academic/candidates').json()['items']]==['old-key']


def test_trade(monkeypatch):
    c,_=seed(monkeypatch)
    vals=extra_feeds.trade()
    assert vals['DEU','2024']==8517373850.546
    result=save(6,vals,['德国'],'test')
    assert result['added']>0
    assert save(6,vals,['德国'],'test')['added']==0
    row=c.get('/api/sources/'+result['ids'][0]).json()
    assert row['publisher']=='UN Comtrade'
    assert research([row],['德国'],2024,'balanced')['markets'][0]['cells'][6]['value']==vals['DEU','2024']


def test_charging(tmp_path,monkeypatch):
    monkeypatch.setattr(extra_feeds,'DATA',tmp_path)
    (tmp_path/'iea_ev.csv').write_text("""region,category,parameter,unit,year,powertrain,value
Germany,Historical,EV charging points,charging points,2023,Publicly available fast,5
Germany,Historical,EV charging points,charging points,2023,Publicly available slow,11
Germany,Historical,EV charging points,charging points,2022,Publicly available slow,8
Germany,STEPS,EV charging points,charging points,2024,Publicly available total,70
""",'utf8')
    assert extra_feeds.charging()=={('DEU','2023'):16}


def test_rank(monkeypatch):
    model=local_rank.fit([('consumer demand '+x,1) for x in ('china','germany')]+[('battery cell '+x,0) for x in ('china','germany')])
    monkeypatch.setattr(local_rank,'load_model',lambda:model)
    items=[{'title':'battery cell'},{'title':'consumer demand'}]
    local_rank.prioritize(items)
    assert [x['title'] for x in items]==['consumer demand','battery cell']


def test_year_target(monkeypatch):
    c,_=seed(monkeypatch)
    params=dict(countries=['德国','塞舌尔'],industry='新能源汽车',target_year=2024)
    url='/api/decision/statistics/2'
    result=c.post(url,json=params).json()
    assert result['added']==1 and result['absent']==['塞舌尔']
    assert c.post(url,json=params).json()['skipped']==1
    assert c.post(url,json=dict(params,target_year=2023)).json()['added']==1


def test_local_reroute(monkeypatch):
    from test_academic_review import model
    c,item=seed(monkeypatch)
    monkeypatch.setattr(review,'V5',False)
    model(monkeypatch,payload())
    result=review.evaluate(item,item['record'])
    result.update(algorithm='academic-admission-v6',threshold=70,modelScores=dict(relevance=[64,95],fidelity=[95,88]),
                  secondQuote='vehicle buyers in Thailand',blocks=['模型分差超过 20 分'],decision='manual_required',
                  score=90.03,raw_score=90.03,reason='模型分差超过 20 分')
    key=item['url_key']
    review.apply_review(key,item,item['record'],result,'admin')
    monkeypatch.setattr(review,'V5',True)
    monkeypatch.setattr(httpx,'post',lambda *a,**kw:1/0)
    url='/api/academic/reroute'
    row,=c.get(url).json()['items']
    assert c.post(url,json=dict(key=key,token='0'*64)).status_code==409
    for changes in [dict(flags=['retracted']),dict(blocks=['风险']),dict(input_hash='changed'),
                    dict(modelScores=dict(relevance=[64,95],fidelity=[95,73]))]:
        assert not review.reroute_candidate(dict(item,summary=result['summary']),dict(item['record'],aiReview=dict(result,**changes)))
    assert c.post(url,json=row).json()['outcome']=='auto_published'
    assert c.post(url,json=row).status_code==409
    assert c.get(url).json()['items']==[]
    new,old=c.get(f'/api/academic/candidates/{key}/reviews').json()['items']
    assert new['body']['grade']=='B' and new['body']['score']==old['body']['score']
    assert old['body']['decision']=='manual_required'


def test_policy_state():
    from app.discovery_routes import Decision
    import pytest
    with pytest.raises(ValueError):
        Decision(action='publish',kind='政策公告',policy_state='自动生效')


def test_numbered_evidence():
    import pytest
    from app.trust_score import evidence_segments,parse_qwen
    text="Thailand’s charging network expanded. "*55
    segments=evidence_segments(text)
    assert len(segments)>1 and all(s in text and 8<=len(s)<=400 for s in segments.values())
    def read(**changes):
        q=dict(relevance='88',fidelity=90.0,risk=False,reason='checked',evidence_id=2)
        q.update(changes)
        return parse_qwen(dict(finish_reason='stop',message=dict(content=json.dumps(q))),segments,text)
    assert read()['quote']==segments['2']
    assert read()['relevance']==88
    for args,code in [({'risk':'false'},'RISK'),({'evidence_id':0},'EVIDENCE_ID'),
                      ({'relevance':101},'RELEVANCE'),({'fidelity':True},'FIDELITY'),
                      ({'reason':''},'REASON')]:
        with pytest.raises(ValueError,match='QWEN_'+code):
            read(**args)


def test_unquoted_claim_is_removed_and_reviewed(monkeypatch):
    from test_academic_review import model
    c,item=seed(monkeypatch)
    value=payload()
    value['study_period']={'text':'2024','quote':'  '}
    model(monkeypatch,value)
    report=review.run_review_job(review.create_review_job('admin'))
    assert report['counts']['manual']==1 and not report['counts']['failed']
    saved=c.get('/api/academic/candidates').json()['items'][0]['record']['aiReview']
    assert saved['extracted']['study_period']=={'text':'未载明','quote':''}
    assert '数据采集期' in saved['reason'] and saved['score'] is not None
    assert saved['dimensions']['clarity']['score']==13
