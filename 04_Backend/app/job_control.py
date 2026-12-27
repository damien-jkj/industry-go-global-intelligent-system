"""Durable cancellation, heartbeat recovery and fenced academic worker writes."""
import functools,json,os,socket,threading,time,uuid
from sqlalchemy import select,insert,update
from .database import engine,metadata,academic_jobs,academic_runtime,watches,refresh_jobs

BOOT_TIME=time.time()
OWNER=uuid.uuid4().hex
ACTIVE=('running','stopping')
HEARTBEAT_TIMEOUT=20
STOP_GRACE=10

class TaskStopped(Exception):pass


def require_running(connection,job_id):
    state=connection.execute(select(academic_jobs.c.status).where(academic_jobs.c.id==job_id).with_for_update()).scalar_one_or_none()
    if state!='running':raise TaskStopped()


def check_stop(job_id):
    with engine().connect() as c:
        status=c.execute(select(academic_jobs.c.status).where(academic_jobs.c.id==job_id)).scalar_one_or_none()
    if status!='running':raise TaskStopped()


def _finish(c,row,state,body,now):
    """Caller holds the job row lock. Never release a newer job's provider slot."""
    c.execute(update(academic_jobs).where(academic_jobs.c.id==row['id']).values(status=state,body=json.dumps(body,ensure_ascii=False),finished=now))
    c.execute(update(refresh_jobs).where(refresh_jobs.c.id==row['id']).values(status=state,finished=now,message=json.dumps(body.get('counts',{}),ensure_ascii=False)[:300]))
    others=c.execute(select(academic_jobs.c.id).where(academic_jobs.c.provider==row['provider'],academic_jobs.c.id!=row['id'],academic_jobs.c.status.in_(ACTIVE))).first()
    if not others:
        watch=c.execute(select(watches).where(watches.c.source_id=='academic:'+row['provider'])).mappings().first()
        if watch:
            values={'lease_until':0,'last_checked':now}
            if row['provider']!='ai-review':values['next_due']=now+watch['interval_hours']*3600
            if state in ('completed','partial'):values['last_success']=now
            c.execute(update(watches).where(watches.c.source_id==watch['source_id']).values(**values))


def finish_job(job_id,state,body):
    with engine().begin() as c:
        row=c.execute(select(academic_jobs).where(academic_jobs.c.id==job_id).with_for_update()).mappings().one()
        if row['status'] not in ACTIVE:return row['status']
        if row['status']=='stopping':
            state='stopped';body['progress']='任务已停止'
        _finish(c,row,state,body,time.time())
    return state


def recover_jobs(now=None):
    """Recover missing workers. Legacy web jobs predate this process; schedulers are excluded."""
    now=time.time() if now is None else now
    e=engine();metadata.create_all(e)
    with e.connect() as c:
        ids=c.execute(select(academic_jobs.c.id).where(academic_jobs.c.status.in_(ACTIVE))).scalars().all()
    recovered=[]
    for job_id in ids:
        with e.begin() as c:
            row=c.execute(select(academic_jobs).where(academic_jobs.c.id==job_id).with_for_update()).mappings().first()
            if not row or row['status'] not in ACTIVE:continue
            body=json.loads(row['body'])
            runtime=c.execute(select(academic_runtime).where(academic_runtime.c.job_id==job_id)).mappings().first()
            reason=None
            if runtime:
                if row['status']=='stopping' and runtime['stop_requested'] is not None and now-runtime['stop_requested']>STOP_GRACE:
                    reason='停止请求已收尾；后续写入已被任务状态阻止'
                elif now-runtime['heartbeat']>HEARTBEAT_TIMEOUT:reason='执行进程心跳失联，任务已收尾'
            elif body.get('runtime_tracking'):
                stop_time=body.get('stop_requested_at')
                if row['status']=='stopping' and stop_time and now-stop_time>STOP_GRACE:reason='任务尚未开始执行，停止请求已收尾'
                elif now-body.get('submitted_at',row['created'])>30:reason='任务未被执行进程接收，已标记中断'
            elif body.get('actor')!='scheduler' and body.get('submitted_at',row['created'])<BOOT_TIME-2:
                reason='旧后端重启前的任务已结束，恢复残留状态'
            if reason:
                state='stopped' if row['status']=='stopping' else 'interrupted'
                body['progress']='任务已停止' if state=='stopped' else '执行已中断，可重新发起'
                body.setdefault('notes',[]).append(reason)
                body['recovered_at']=now
                _finish(c,row,state,body,now);recovered.append(job_id)
    return recovered


def claim_slot(c,provider,now,scheduled=False):
    watch=c.execute(select(watches).where(watches.c.source_id=='academic:'+provider).with_for_update()).mappings().one()
    if scheduled and (not watch['enabled'] or watch['next_due']>now):return False
    active=c.execute(select(academic_jobs.c.id).where(academic_jobs.c.provider==provider,academic_jobs.c.status.in_(ACTIVE))).first()
    if active:return False
    # The locked watch row serializes claims. Job state, not rounded FLOAT lease, is authoritative.
    c.execute(update(watches).where(watches.c.source_id==watch['source_id']).values(lease_until=now+3600))
    return True


def managed_job(function):
    @functools.wraps(function)
    def wrapped(job_id,*args,**kwargs):
        e=engine();metadata.create_all(e);quit_event=threading.Event()
        with e.begin() as c:
            row=c.execute(select(academic_jobs).where(academic_jobs.c.id==job_id).with_for_update()).mappings().one()
            if row['status'] not in ACTIVE:return {'status':row['status'],**json.loads(row['body'])}
            old=c.execute(select(academic_runtime).where(academic_runtime.c.job_id==job_id)).mappings().first()
            if old:return {'status':'busy'}
            body=json.loads(row['body']);stop_time=body.get('stop_requested_at')
            c.execute(insert(academic_runtime).values(job_id=job_id,owner=OWNER,host=socket.gethostname()[:200],process_id=os.getpid(),heartbeat=time.time(),stop_requested=stop_time))
        def heartbeat():
            while not quit_event.wait(2):
                try:
                    with e.begin() as c:
                        c.execute(update(academic_runtime).where(academic_runtime.c.job_id==job_id,academic_runtime.c.owner==OWNER).values(heartbeat=time.time()))
                except Exception:pass  # A later reader recovers expired heartbeats; never fake progress.
        thread=threading.Thread(target=heartbeat,daemon=True,name='academic-heartbeat');thread.start()
        try:return function(job_id,*args,**kwargs)
        except BaseException:
            with e.connect() as c:current=c.execute(select(academic_jobs).where(academic_jobs.c.id==job_id)).mappings().one()
            body=json.loads(current['body']);body['progress']='执行线程退出，任务已中断'
            finish_job(job_id,'interrupted',body)
            raise
        finally:
            quit_event.set();thread.join(timeout=1)
    return wrapped


def interruptible_call(job_id,call,timeout=180):
    """Only pure fetch/evaluation functions run here; database writes stay in worker.

    A daemon may finish its in-flight HTTP request after cancellation, but its
    result is discarded and it cannot publish or start another model request.
    """
    import queue,threading,time
    check_stop(job_id)
    results=queue.Queue(maxsize=1)
    def invoke():
        try:results.put((True,call()))
        except Exception as exc:results.put((False,exc))
    threading.Thread(target=invoke,daemon=True,name='academic-request').start()
    started=time.perf_counter()
    while True:
        check_stop(job_id)
        if time.perf_counter()-started>timeout:raise TimeoutError('REQUEST_WALL_TIME_LIMIT')
        try:ok,value=results.get(timeout=.5)
        except queue.Empty:continue
        check_stop(job_id)
        if ok:return value
        raise value
