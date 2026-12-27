import json,time
from datetime import datetime,timezone
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import select,update,insert
from .watch_settings import configure,states
from .database import engine,metadata,watches,refresh_jobs,candidates,sources,revisions
from .store import current_user,read_sources
from .refresh_service import ensure_watch,check_source
router=APIRouter(prefix='/api/updates',tags=['资料更新中心'])
def admin(user=Depends(current_user)):
    if user['role']!='管理员':raise HTTPException(403,detail={'code':'ADMIN_REQUIRED'})
    return user
@router.get('/sources')
def watched(user=Depends(admin)):
    rows=read_sources();e=engine();metadata.create_all(e)
    with e.connect() as c:state=states(c)
    return {'items':[dict(r,watch=state.get(r['id'],{'enabled':0,'use_ai':False,'interval_hours':168,'next_due':None,'last_checked':None,'last_success':None})) for r in rows]}
class Schedule(BaseModel):
    use_ai:bool|None=None
    enabled:bool
    interval_hours:int=Field(ge=24,le=720)
@router.put('/sources/{source_id}/schedule')
def schedule(source_id:str,body:Schedule,user=Depends(admin)):
    if source_id not in {r['id'] for r in read_sources()}:raise HTTPException(404,detail={'code':'SOURCE_NOT_FOUND'})
    ensure_watch(source_id)
    configure(source_id,body)
    return {'ok':True,'worker_required':True}
class Check(BaseModel):
    source_id:str=Field(min_length=1,max_length=100)
    use_ai:bool=True
@router.post('/check')
def run_check(body:Check,user=Depends(admin)):
    try:return check_source(body.source_id,user['account'],body.use_ai)
    except ValueError:raise HTTPException(404,detail={'code':'SOURCE_NOT_FOUND'}) from None
@router.get('/jobs')
def jobs(user=Depends(admin)):
    e=engine();metadata.create_all(e)
    with e.connect() as c:return {'items':[dict(r) for r in c.execute(select(refresh_jobs).order_by(refresh_jobs.c.started.desc()).limit(100)).mappings()]}
@router.get('/candidates')
def pending(state:Literal['pending','published','rejected']='pending',user=Depends(admin)):
    e=engine();metadata.create_all(e)
    with e.connect() as c:
        rows=[dict(r) for r in c.execute(select(candidates).where(candidates.c.status==state).order_by(candidates.c.created.desc()).limit(100)).mappings()]
        ids=[r['id'] for r in rows]
        initial=set(c.execute(select(refresh_jobs.c.candidate_id).where(refresh_jobs.c.candidate_id.in_(ids),refresh_jobs.c.message.like('首次联网检查%'))).scalars()) if ids else set()
        return {'items':[dict(r,kind='initial_snapshot' if r['id'] in initial else 'content_change') for r in rows]}
class Decision(BaseModel):
    action:Literal['publish','reject']
    summary:str=Field(default='',max_length=3000)
    period:str=Field(default='',max_length=500)
    scope:str=Field(default='',max_length=3000)
@router.post('/candidates/{candidate_id}/decision')
def decide(candidate_id:str,body:Decision,user=Depends(admin)):
    e=engine()
    with e.begin() as c:
        candidate=c.execute(select(candidates).where(candidates.c.id==candidate_id).with_for_update()).mappings().first()
        if not candidate:raise HTTPException(404,detail={'code':'CANDIDATE_NOT_FOUND'})
        if candidate['status']!='pending':raise HTTPException(409,detail={'code':'ALREADY_REVIEWED'})
        if body.action=='publish':
            if not all(v.strip() for v in [body.summary,body.period,body.scope]):raise HTTPException(422,detail={'code':'REVIEW_FIELDS_REQUIRED'})
            row=c.execute(select(sources).where(sources.c.id==candidate['source_id']).with_for_update()).mappings().first()
            if not row or row['version']!=candidate['base_version']:raise HTTPException(409,detail={'code':'VERSION_CONFLICT'})
            watch=c.execute(select(watches).where(watches.c.source_id==candidate['source_id']).with_for_update()).mappings().first()
            if not watch or watch['last_hash']!=candidate['body_hash'] or watch['lease_until']>time.time():
                raise HTTPException(409,detail={'code':'SOURCE_SNAPSHOT_CHANGED'})
            record=json.loads(row['body']);record.update(summary=body.summary.strip(),period=body.period.strip(),scope=body.scope.strip(),reviewStatus='已人工复核',reviewedAt=datetime.now(timezone.utc).date().isoformat(),snapshotHash=candidate['body_hash'],checkedAt=candidate['created'])
            if candidate['model_used']:record['curation']='ai'
            version=row['version']+1;payload=json.dumps(record,ensure_ascii=False)
            c.execute(update(sources).where(sources.c.id==row['id']).values(body=payload,version=version))
            c.execute(insert(revisions).values(id=row['id'],version=version,body=payload,actor=user['account'],created=time.time()))
        c.execute(update(candidates).where(candidates.c.id==candidate_id).values(status='published' if body.action=='publish' else 'rejected',reviewer=user['account'],reviewed=time.time()))
    return {'ok':True,'status':'published' if body.action=='publish' else 'rejected'}
