import copy,json
from types import SimpleNamespace
import httpx,pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.main import app
from app import academic_service as svc
from app import academic_review as review
from app.database import engine,discoveries,revisions
from test_academic import client,paper,settings

ABSTRACT=('We surveyed 400 vehicle buyers in Thailand in July 2024 using a structured questionnaire. Electric vehicle platform preferences were analysed using regression. '*7)

def payload(relevance=25,quality=20,method=True,period=True,flags=None):
    return {'relevance':{'score':relevance,'reason':'Related to Thai electric vehicle','quotes':['vehicle buyers in Thailand']},'summary_quality':{'score':quality,'reason':'Summary stays within the supplied survey','quotes':['Electric vehicle platform preferences']},'method':{'text':'Structured questionnaire' if method else '未载明','quote':'using a structured questionnaire' if method else ''},'population':{'text':'400 Thai vehicle buyers','quote':'400 vehicle buyers in Thailand'},'study_period':{'text':'July 2024' if period else '未载明','quote':'July 2024' if period else ''},'countries':['泰国'],'industry':'新能源汽车','summary':'基于泰国购车样本的研究摘要，不外推全国。','scope':'Only the supplied sample; no causal or current-policy claims','flags':flags or []}

def seed(monkeypatch):
    c=client();sample=paper(777);sample['abstract']=ABSTRACT
    monkeypatch.setattr(svc,'request_page',lambda *args:([sample],True));monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    svc.save_config('crossref',settings(auto_review=False));svc.run_job(svc.create_job('crossref','admin'))
    return c,c.get('/api/academic/candidates').json()['items'][0]

def model(monkeypatch,value):
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-key')
    def respond(*args,**kwargs):
        assert 'untrusted data' in kwargs['json']['messages'][0]['content']
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),json={'choices':[{'message':{'content':json.dumps(value)}}]})
    monkeypatch.setattr(review.httpx,'post',respond)


def test_high_score_auto_publishes_with_ai_status_and_audit(monkeypatch):
    c,item=seed(monkeypatch);model(monkeypatch,payload());before=c.get('/api/sources').json()['total']
    result=c.post('/api/academic/review',json={'limit':200})
    assert result.status_code==202
    assert c.get('/api/academic/candidates').json()['total']==0
    source=c.get('/api/sources/DISC-'+item['url_key'][:32]).json()
    assert source['curation']=='ai' and source['reviewStatus']=='AI审核通过'
    assert source['reviewedAt'] is None and source['aiReview']['score']==100
    assert source['research']['studyPeriod']=='July 2024'
    assert c.get('/api/sources').json()['total']==before+1
    history=c.get('/api/sources/'+source['id']+'/versions').json()['items']
    assert history[0]['actor']=='ai-review:admin'
    assert c.post('/api/academic/review',json={}).status_code==202
    assert c.get('/api/sources').json()['total']==before+1

@pytest.mark.parametrize('quality,expected',[(17,60),(18,61)])
def test_strict_60_boundary(monkeypatch,quality,expected):
    c,item=seed(monkeypatch)
    response=payload(relevance=20,quality=quality,method=False,period=False)
    response['population']={'text':'未载明','quote':''}
    model(monkeypatch,response)
    item['record']['research'].update(journal='未载明',authors=[])
    item['record']['research']['publisher']='未载明'
    from sqlalchemy import update
    with engine().begin() as conn:conn.execute(update(discoveries).where(discoveries.c.url_key==item['url_key']).values(record=json.dumps(item['record'])))
    result=review.evaluate(item,item['record'])
    assert result['score']==expected
    assert result['decision']==('auto_publish' if expected>60 else 'manual_required')
    review.run_review_job(review.create_review_job('admin'))
    assert c.get('/api/academic/candidates').json()['total']==(1 if expected<=60 else 0)


def test_risk_flags_cap_score_and_keep_manual_queue(monkeypatch):
    c,item=seed(monkeypatch);model(monkeypatch,payload(flags=['unsupported_scope']))
    review.run_review_job(review.create_review_job('admin'))
    candidate=c.get('/api/academic/candidates').json()['items'][0]
    assert candidate['record']['aiReview']['score']==60
    assert candidate['record']['aiReview']['raw_score']==100
    assert candidate['record']['aiReview']['decision']=='manual_required'
    job=review.create_review_job('admin');result=review.run_review_job(job)
    assert result['counts']['received']==0  # Do not repay for identical completed assessments.


def test_invalid_quote_or_model_failure_never_auto_publishes(monkeypatch):
    c,item=seed(monkeypatch);bad=payload();bad['method']['quote']='invented original source quotation';model(monkeypatch,bad)
    review.run_review_job(review.create_review_job('admin'))
    candidate=c.get('/api/academic/candidates').json()['items'][0]
    assert candidate['record']['aiReview']['score'] is None
    assert candidate['record']['aiReview']['decision']=='manual_required'
    model(monkeypatch,payload());review.run_review_job(review.create_review_job('admin',force=True))
    assert c.get('/api/academic/candidates').json()['total']==0


def test_metadata_only_and_missing_model_are_not_synthetic_scores(monkeypatch):
    c,item=seed(monkeypatch)
    assert c.post('/api/academic/review',json={}).status_code==503
    model(monkeypatch,payload());item['body_text']=''
    result=review.evaluate(item,item['record'])
    assert result['score']==0 and not result['model_used'] and result['decision']=='manual_required'


def test_changed_candidate_or_human_publication_not_overwritten(monkeypatch):
    c,item=seed(monkeypatch);model(monkeypatch,payload());result=review.evaluate(item,item['record'])
    human={'action':'publish','title':item['record']['title'],'country':'泰国','industry':'新能源汽车','published':'2025','summary':'Human-reviewed summary','period':'2024','scope':'Human reviewed scope','confirmed':True}
    assert c.post('/api/discovery/candidates/'+item['url_key']+'/decision',json=human).status_code==200
    assert review.apply_review(item['url_key'],item,item['record'],result,'admin')=='skipped'
    stored=c.get('/api/sources/DISC-'+item['url_key'][:32]).json()
    assert stored['reviewStatus']=='已人工复核' and stored['summary']=='Human-reviewed summary'


def test_new_search_automatically_runs_review_when_enabled(monkeypatch):
    c=client();sample=paper(123);sample['abstract']=ABSTRACT
    monkeypatch.setattr(svc,'request_page',lambda *args:([sample],True));monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    svc.save_config('crossref',settings(auto_review=True));model(monkeypatch,payload())
    svc.run_job(svc.create_job('crossref','admin'))
    assert c.get('/api/academic/candidates').json()['total']==0
    records=c.get('/api/sources',params={'q':'fixture nonmatching'}).json()
    jobs=c.get('/api/academic/jobs').json()['items']
    assert any(j['body'].get('task')=='ai-review' and j['body']['counts']['auto_published']==1 for j in jobs)


def test_consecutive_model_failures_stop_batch_without_losing_candidates(monkeypatch):
    c=client();samples=[]
    for n in range(8):
        sample=paper(900+n);sample['abstract']=ABSTRACT;samples.append(sample)
    monkeypatch.setattr(svc,'request_page',lambda *args:(samples,True));monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    svc.save_config('crossref',settings(auto_review=False));svc.run_job(svc.create_job('crossref','admin'))
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-test-key')
    def fail(*args,**kwargs):raise RuntimeError('synthetic model failure')
    monkeypatch.setattr(review.httpx,'post',fail)
    result=review.run_review_job(review.create_review_job('admin'))
    assert result['status']=='partial' and result['counts']['failed']==3
    assert c.get('/api/academic/candidates').json()['total']==8
    assert review.run_review_job(review.create_review_job('admin'))['counts']['received']==5


def test_repeated_assessments_keep_history(monkeypatch):
    c,item=seed(monkeypatch);model(monkeypatch,payload(flags=['unsupported_scope']))
    review.run_review_job(review.create_review_job('admin'))
    model(monkeypatch,payload());review.run_review_job(review.create_review_job('admin',force=True))
    history=c.get('/api/academic/candidates/'+item['url_key']+'/reviews').json()['items']
    assert len(history)==2
    assert {event['body']['score'] for event in history}=={60,100}
    assert all(event['body']['algorithm']==review.VERSION for event in history)


def test_future_publication_year_is_capped_for_manual_review(monkeypatch):
    from datetime import date
    c,item=seed(monkeypatch);model(monkeypatch,payload())
    item['record']['published']=str(date.today().year+1)
    result=review.evaluate(item,item['record'])
    assert result['score']==60 and result['decision']=='manual_required'


def test_review_queue_does_not_sort_large_abstracts(monkeypatch):
    from sqlalchemy import event
    c,item=seed(monkeypatch);statements=[]
    def capture(conn,cursor,statement,parameters,context,executemany):statements.append(statement)
    event.listen(engine(),'before_cursor_execute',capture)
    try:job=review.create_review_job('admin',force=True)
    finally:event.remove(engine(),'before_cursor_execute',capture)
    assert job
    sorts=[sql for sql in statements if 'FROM discovered_documents' in sql and 'ORDER BY' in sql]
    assert sorts and all('body_text' not in sql.split('FROM')[0] and 'record' not in sql.split('FROM')[0] for sql in sorts)


def test_empty_review_queue_explains_no_work(monkeypatch):
    client();model(monkeypatch,payload())
    result=review.run_review_job(review.create_review_job('admin'))
    assert result['status']=='completed' and result['counts']['received']==0
    assert any('没有需要审核' in n for n in result['notes'])


def test_rounded_mysql_timestamp_does_not_prevent_model_call(monkeypatch):
    from sqlalchemy import update
    from app.database import academic_jobs
    c,item=seed(monkeypatch);model(monkeypatch,payload())
    job=review.create_review_job('admin')
    with engine().begin() as conn:
        conn.execute(update(academic_jobs).where(academic_jobs.c.id==job).values(created=review.time.time()-10000))
    result=review.run_review_job(job)
    assert result['status']=='completed'
    assert result['counts']['reviewed']==1 and result['counts']['ai_used']==1
    assert result['counts']['auto_published']==1


def test_review_budget_still_stops_actual_long_running_work(monkeypatch):
    c,item=seed(monkeypatch);model(monkeypatch,payload())
    job=review.create_review_job('admin');ticks=iter([0,3001])
    monkeypatch.setattr(review.time,'monotonic',lambda:next(ticks))
    result=review.run_review_job(job)
    assert result['status']=='partial' and result['counts']['ai_used']==0
    assert any('50' in note for note in result['notes'])



def test_useful_bounded_abstract_with_missing_details_can_pass(monkeypatch):
    c,item=seed(monkeypatch)
    value=payload(relevance=18,quality=15,method=False,period=False)
    value['population']={'text':'未载明','quote':''}
    model(monkeypatch,value)
    result=review.evaluate(item,item['record'])
    assert result['dimensions']['clarity']['score']==0
    assert result['score']==68 and result['decision']=='auto_publish'


@pytest.mark.parametrize('relevance,quality',[(11,20),(25,11)])
def test_low_relevance_or_unfaithful_summary_still_requires_manual(monkeypatch,relevance,quality):
    c,item=seed(monkeypatch);model(monkeypatch,payload(relevance=relevance,quality=quality))
    result=review.evaluate(item,item['record'])
    assert result['raw_score']>60 and result['score']==60
    assert result['decision']=='manual_required'
