import json
from sqlalchemy import select,update
from app import academic_service as svc,academic_review as review
from app.database import engine,academic_jobs,watches
from test_academic import client,paper,settings
from test_academic_review import model,payload,ABSTRACT


def test_stop_before_review_makes_no_model_calls_and_releases_lease(monkeypatch):
    c=client();model(monkeypatch,payload())
    job=review.create_review_job('admin')
    assert client('enterprise').post('/api/academic/jobs/'+job+'/stop').status_code==403
    assert c.post('/api/academic/jobs/missing/stop').status_code==404
    assert c.post('/api/academic/jobs/'+job+'/stop').json()['status']=='stopping'
    result=review.run_review_job(job)
    assert result['status']=='stopped' and result['counts']['ai_used']==0
    with engine().connect() as conn:
        assert conn.execute(select(watches.c.lease_until).where(watches.c.source_id=='academic:ai-review')).scalar_one()==0
    assert c.post('/api/academic/jobs/'+job+'/stop').json()['status']=='stopped'


def test_stop_during_review_discards_in_flight_result(monkeypatch):
    c=client();samples=[paper(601),paper(602)]
    for item in samples:item['abstract']=ABSTRACT
    monkeypatch.setattr(svc,'request_page',lambda *args:(samples,True));monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    svc.save_config('crossref',settings(auto_review=False));svc.run_job(svc.create_job('crossref','admin'))
    model(monkeypatch,payload());job=review.create_review_job('admin');evaluate=review.evaluate
    def evaluate_and_stop(item,record):
        result=evaluate(item,record)
        assert c.post('/api/academic/jobs/'+job+'/stop').status_code==200
        return result
    monkeypatch.setattr(review,'evaluate',evaluate_and_stop)
    result=review.run_review_job(job)
    assert result['status']=='stopped' and result['counts']['auto_published']==0
    assert result['counts']['ai_used']==0
    assert c.get('/api/academic/candidates').json()['total']==2


def test_stop_during_scan_does_not_chain_ai_review(monkeypatch):
    c=client();svc.save_config('crossref',settings(auto_review=True));model(monkeypatch,payload())
    job=svc.create_job('crossref','admin')
    def fetch(*args):
        c.post('/api/academic/jobs/'+job+'/stop')
        return [paper(603)],True
    monkeypatch.setattr(svc,'request_page',fetch)
    result=svc.run_job(job)
    assert result['status']=='stopped'
    jobs=c.get('/api/academic/jobs').json()['items']
    assert len(jobs)==1 and jobs[0]['status']=='stopped'


def test_active_stop_control_ignores_rounded_database_time():
    c=client();job=review.create_review_job('admin')
    with engine().begin() as conn:conn.execute(update(academic_jobs).where(academic_jobs.c.id==job).values(created=0))
    assert c.get('/api/academic/jobs').json()['items'][0]['status']=='running'
    assert c.post('/api/academic/jobs/'+job+'/stop').json()['status']=='stopping'
    assert c.get('/api/academic/jobs').json()['items'][0]['status']=='stopping'



def test_blocked_request_does_not_delay_stop_or_publish_late_result(monkeypatch):
    import threading,time
    from app.job_control import interruptible_call,TaskStopped
    c=client();job=review.create_review_job('admin')
    entered=threading.Event();release=threading.Event();finished=threading.Event();outcome=[]
    def blocked():
        entered.set();release.wait(10);finished.set();return 'late result'
    def worker():
        try:outcome.append(interruptible_call(job,blocked))
        except TaskStopped:outcome.append('stopped')
    worker_thread=threading.Thread(target=worker)
    worker_thread.start()
    try:
        assert entered.wait(2)
        assert c.post('/api/academic/jobs/'+job+'/stop').status_code==200
        worker_thread.join(2)
        assert not worker_thread.is_alive() and outcome==['stopped']
        assert not finished.is_set()
    finally:
        release.set();worker_thread.join(2);finished.wait(2)
    assert outcome==['stopped']



def test_finalize_orphan_stop_is_idempotent_and_releases_lease():
    from scripts.finalize_stopped_job import finalize
    c=client();job=review.create_review_job('admin')
    c.post('/api/academic/jobs/'+job+'/stop')
    assert finalize(job)=='stopped' and finalize(job)=='stopped'
    assert c.get('/api/academic/jobs').json()['items'][0]['status']=='stopped'
    with engine().connect() as conn:
        assert conn.execute(select(watches.c.lease_until).where(watches.c.source_id=='academic:ai-review')).scalar_one()==0
