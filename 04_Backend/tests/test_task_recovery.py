import json,time
import pytest
from sqlalchemy import select,update,insert
from app.database import engine,academic_jobs,academic_runtime,watches
from app import academic_review as review
from app import job_control as control
from test_academic import client
from test_academic_review import seed,model,payload


def job_record(job_id):
    with engine().connect() as c:return c.execute(select(academic_jobs).where(academic_jobs.c.id==job_id)).mappings().one()


def runtime(job_id,heartbeat=None,stop=None):
    with engine().begin() as c:c.execute(insert(academic_runtime).values(job_id=job_id,owner='test-owner',host='test-host',process_id=123,heartbeat=heartbeat or time.time(),stop_requested=stop))


def test_legacy_stopping_job_from_previous_web_process_is_recovered():
    c=client();job=review.create_review_job('admin');row=job_record(job);body=json.loads(row['body'])
    body.pop('runtime_tracking');body['submitted_at']=control.BOOT_TIME-100
    body['counts'].update(reviewed=63,auto_published=48,manual=15,failed=7)
    with engine().begin() as conn:conn.execute(update(academic_jobs).where(academic_jobs.c.id==job).values(status='stopping',body=json.dumps(body)))
    data=c.get('/api/academic/jobs').json()['items'][0]
    assert data['status']=='stopped' and data['body']['counts']['auto_published']==48
    assert data['created']==body['submitted_at']
    assert job_record(job)['status']=='stopped'
    with engine().connect() as conn:assert conn.execute(select(watches.c.lease_until).where(watches.c.source_id=='academic:ai-review')).scalar_one()==0
    assert review.create_review_job('admin')


def test_stale_heartbeat_recovers_but_healthy_other_owner_is_preserved():
    client();job=review.create_review_job('admin');now=time.time();runtime(job,now)
    assert not control.recover_jobs(now+5)
    assert job_record(job)['status']=='running'
    assert control.recover_jobs(now+control.HEARTBEAT_TIMEOUT+1)==[job]
    assert job_record(job)['status']=='interrupted'


def test_stopping_grace_finishes_even_if_heartbeat_is_alive():
    c=client();job=review.create_review_job('admin');runtime(job)
    assert c.post('/api/academic/jobs/'+job+'/stop').json()['status']=='stopping'
    control.recover_jobs(time.time()+control.STOP_GRACE+1)
    assert job_record(job)['status']=='stopped'


def test_recovered_worker_cannot_publish_or_release_newer_task_slot(monkeypatch):
    c,item=seed(monkeypatch);model(monkeypatch,payload());result=review.evaluate(item,item['record'])
    old=review.create_review_job('admin');runtime(old,time.time()-100)
    control.recover_jobs();assert job_record(old)['status']=='interrupted'
    new=review.create_review_job('admin');assert new
    before=c.get('/api/sources').json()['total']
    with pytest.raises(control.TaskStopped):review.apply_review(item['url_key'],item,item['record'],result,'admin',job_id=old)
    assert c.get('/api/sources').json()['total']==before
    control.finish_job(old,'completed',json.loads(job_record(old)['body']))
    assert job_record(new)['status']=='running'
    with engine().connect() as conn:assert conn.execute(select(watches.c.lease_until).where(watches.c.source_id=='academic:ai-review')).scalar_one()>0


def test_rounded_or_expired_watch_does_not_allow_two_live_jobs():
    client();old=review.create_review_job('admin');assert old
    with engine().begin() as c:c.execute(update(watches).where(watches.c.source_id=='academic:ai-review').values(lease_until=0))
    assert review.create_review_job('admin') is None


def test_unstarted_stop_and_worker_exception_both_release_the_slot():
    c=client();job=review.create_review_job('admin')
    c.post('/api/academic/jobs/'+job+'/stop')
    control.recover_jobs(time.time()+control.STOP_GRACE+1)
    assert job_record(job)['status']=='stopped'
    other=review.create_review_job('admin')
    @control.managed_job
    def crash(job_id):raise KeyboardInterrupt()
    with pytest.raises(KeyboardInterrupt):crash(other)
    assert job_record(other)['status']=='interrupted'
    assert review.create_review_job('admin')


def test_exact_json_submission_time_orders_recent_jobs():
    c=client();job=review.create_review_job('admin');row=job_record(job);body=json.loads(row['body'])
    control.finish_job(job,'completed',body)
    with engine().begin() as conn:
        conn.execute(update(academic_jobs).where(academic_jobs.c.id==job).values(created=0))
        conn.execute(insert(academic_jobs).values(id='newer',provider='ai-review',status='completed',created=0,body=json.dumps({**body,'submitted_at':body['submitted_at']+60})))
    items=c.get('/api/academic/jobs').json()['items']
    assert [r['id'] for r in items]==['newer',job]


def test_same_job_cannot_be_executed_twice(monkeypatch):
    import threading
    client();job=review.create_review_job('admin');entered=threading.Event();release=threading.Event()
    @control.managed_job
    def blocked(job_id):
        entered.set();release.wait(3)
        control.finish_job(job_id,'completed',json.loads(job_record(job_id)['body']))
        return {'status':'completed'}
    thread=threading.Thread(target=blocked,args=(job,));thread.start()
    try:
        assert entered.wait(2)
        assert blocked(job)=={'status':'busy'}
        with engine().connect() as c:assert c.execute(select(academic_runtime.c.heartbeat).where(academic_runtime.c.job_id==job)).scalar_one()>0
    finally:release.set();thread.join(3)
