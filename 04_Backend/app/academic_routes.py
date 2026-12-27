"""Admin-only academic API discovery and durable progress endpoints."""
import json,os,time
from datetime import date
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException,BackgroundTasks
from pydantic import BaseModel,Field,model_validator
from .scope import candidate_scope,candidate_record,in_scope
from sqlalchemy import select,update
from .database import engine,metadata,watches,academic_jobs,academic_runtime
from .job_control import recover_jobs
from .update_routes import admin
from .refresh_service import ensure_watch
from . import academic_service as svc
router=APIRouter(prefix='/api/academic',tags=['学术研究发现'])
from .markets import Country,DEFAULT_MARKETS
from .scope import Industry
Direction=Literal['市场规模与增长','消费需求与偏好','市场趋势与预测','渠道与竞争格局','供应链与物流','投资与产业布局','贸易与市场准入']
class Search(BaseModel):
    countries:list[Country]=Field(default_factory=lambda:list(DEFAULT_MARKETS),min_length=1,max_length=len(svc.COUNTRIES))
    industries:list[Industry]=Field(default_factory=lambda:list(svc.TOPICS),min_length=1,max_length=3)
    research_directions:list[Direction]=Field(default_factory=lambda:list(svc.DEFAULT_DIRECTIONS),min_length=1,max_length=7)
    keywords:str=Field(default='',max_length=120)
    from_year:int=Field(default=2020,ge=2000,le=date.today().year)
    until_year:int=Field(default_factory=lambda:date.today().year,ge=2000,le=date.today().year)
    limit:int=Field(default=100,ge=1,le=200)
    sort:Literal['relevance','newest']='relevance'
    local_rank:bool=False
    require_abstract:bool=True
    auto_review:bool=True
    use_ai:bool=False
    ai_limit:int=Field(default=5,ge=0,le=10)
    @model_validator(mode='after')
    def dates(self):
        if self.from_year>self.until_year:raise ValueError('Invalid date range')
        self.countries=list(dict.fromkeys(self.countries));self.industries=list(dict.fromkeys(self.industries));self.research_directions=list(dict.fromkeys(self.research_directions));self.keywords=self.keywords.strip();return self
class Settings(BaseModel):
    search:Search
    enabled:bool=False
    interval_hours:int=Field(default=168,ge=24,le=720)

def provider_exists(provider):
    if provider not in {p['id'] for p in svc.PROVIDERS}:raise HTTPException(404,detail={'code':'PROVIDER_NOT_FOUND'})

@router.get('/providers')
def providers(user=Depends(admin)):
    e=engine();metadata.create_all(e)
    with e.connect() as c:state={r['source_id']:dict(r) for r in c.execute(select(watches)).mappings()}
    from .academic_review import V5
    return {'trust_v5':V5,'research_directions':list(svc.DIRECTIONS),'industries':list(svc.TOPICS),'items':[dict(p,config=svc.config(p['id']),watch=state.get('academic:'+p['id'],{'enabled':0,'interval_hours':168,'lease_until':0}),key_configured=bool(os.environ.get({'openalex':'OPENALEX_API_KEY','semanticscholar':'SEMANTIC_SCHOLAR_API_KEY'}.get(p['id'],''))) if p['id'] in ('openalex','semanticscholar') else None) for p in svc.PROVIDERS]}

@router.put('/providers/{provider}/config')
def configure(provider:str,body:Settings,user=Depends(admin)):
    provider_exists(provider);recover_jobs();ensure_watch('academic:'+provider)
    with engine().connect() as c:watch=c.execute(select(watches).where(watches.c.source_id=='academic:'+provider)).mappings().one()
    with engine().connect() as c:active=c.execute(select(academic_jobs.c.id).where(academic_jobs.c.provider==provider,academic_jobs.c.status.in_(['running','stopping']))).first()
    if active:raise HTTPException(409,detail={'code':'ACADEMIC_TASK_RUNNING'})
    svc.save_config(provider,body.search.model_dump())
    with engine().begin() as c:c.execute(update(watches).where(watches.c.source_id=='academic:'+provider).values(enabled=int(body.enabled),interval_hours=body.interval_hours,next_due=time.time()))
    return {'ok':True,'worker_required':True}

@router.post('/providers/{provider}/scan',status_code=202)
def start(provider:str,tasks:BackgroundTasks,user=Depends(admin)):
    provider_exists(provider);job=svc.create_job(provider,user['account'])
    if not job:raise HTTPException(409,detail={'code':'ACADEMIC_TASK_RUNNING'})
    tasks.add_task(svc.run_job,job)
    return {'job_id':job,'status':'accepted'}

@router.get('/jobs')
def jobs(user=Depends(admin)):
    recover_jobs()
    with engine().connect() as c:rows=c.execute(select(academic_jobs)).mappings().all()
    items=[dict(r,body=json.loads(r['body'])) for r in rows]
    # Legacy MySQL FLOAT fields rounded epochs; exact submission time lives in JSON.
    for item in items:item['created']=item['body'].get('submitted_at',item['created'])
    items.sort(key=lambda item:(item['created'],item['id']),reverse=True)
    return {'items':items[:30]}

@router.get('/candidates')
def candidates(page:int=1,page_size:int=20,user=Depends(admin)):
    if page<1 or page_size<1 or page_size>100:raise HTTPException(422,detail={'code':'INVALID_PAGE'})
    from .database import discoveries
    e=engine();metadata.create_all(e)
    with e.connect() as c:
        from sqlalchemy import func
        condition=(discoveries.c.status=='pending') & discoveries.c.feed_id.like('academic:%') & candidate_scope(discoveries.c.record)
        total=c.execute(select(func.count()).select_from(discoveries).where(condition)).scalar_one()
        # Sort only narrow columns: MySQL filesort must not carry large abstracts/JSON.
        keys=c.execute(select(discoveries.c.url_key).where(condition).order_by(discoveries.c.created.desc(),discoveries.c.url_key.desc()).offset((page-1)*page_size).limit(page_size)).scalars().all()
        rows=c.execute(select(discoveries).where(condition,discoveries.c.url_key.in_(keys))).mappings().all() if keys else []
        by_key={r['url_key']:r for r in rows}
        return {'items':[dict(by_key[key],record=candidate_record(json.loads(by_key[key]['record']))) for key in keys if key in by_key],'total':total,'page':page}

@router.post('/candidates/{key}/summarize')
def summarise(key:str,user=Depends(admin)):
    from .database import discoveries
    from .refresh_service import make_summary
    e=engine()
    with e.connect() as c:item=c.execute(select(discoveries).where(discoveries.c.url_key==key,discoveries.c.feed_id.like('academic:%'))).mappings().first()
    if not item:raise HTTPException(404,detail={'code':'CANDIDATE_NOT_FOUND'})
    if item['status']!='pending':raise HTTPException(409,detail={'code':'ALREADY_REVIEWED'})
    if len(item['body_text'])<80:raise HTTPException(422,detail={'code':'RESEARCH_EVIDENCE_REQUIRED'})
    info=json.loads(item['record'])
    if not in_scope(info):raise HTTPException(422,detail={'code':'INDUSTRY_OUT_OF_SCOPE'})
    info=candidate_record(info)
    try:summary,model,_=make_summary(item['body_text'],item['url'],{'country':' / '.join(info['countries']),'industry':' / '.join(info['industries']),'title':info['title'],'evidence_level':'abstract_only; do not invent sample sizes or claim full-text access'})
    except Exception:raise HTTPException(502,detail={'code':'MODEL_REQUEST_FAILED'}) from None
    if not model:raise HTTPException(503,detail={'code':'MODEL_NOT_CONFIGURED'})
    with e.begin() as c:
        changed=c.execute(update(discoveries).where(discoveries.c.url_key==key,discoveries.c.status=='pending').values(summary=summary,model_used=1))
        if changed.rowcount!=1:raise HTTPException(409,detail={'code':'ALREADY_REVIEWED'})
        current=c.execute(select(discoveries).where(discoveries.c.url_key==key)).mappings().one()
        return dict(current,record=json.loads(current['record']))

class RerouteSelection(BaseModel):
    key:str=Field(min_length=1,max_length=128)
    token:str=Field(min_length=64,max_length=64)


def reroute_rows(key=None):
    import hashlib
    from .database import discoveries as d
    from .academic_review import reroute_candidate
    query=select(d).where(d.c.status=='pending',d.c.feed_id.like('academic:%'),candidate_scope(d.c.record))
    if key is not None:
        query=query.where(d.c.url_key==key)
    with engine().connect() as conn:
        for row in conn.execute(query.execution_options(yield_per=50)).mappings():
            record=json.loads(row['record'])
            result=reroute_candidate(row,record)
            if result:
                token=hashlib.sha256(json.dumps([row['record'],row['url'],row['url_key']]).encode()).hexdigest()
                yield row,record,result,token


@router.get('/reroute')
def preview_reroute(user=Depends(admin)):
    return {'items':[dict(key=row['url_key'],title=record['title'],score=result['score'],
                          reason=record['aiReview']['reason'],token=token)
                     for row,record,result,token in reroute_rows()]}


@router.post('/reroute')
def apply_reroute(body:RerouteSelection,user=Depends(admin)):
    from .academic_review import apply_review
    rows=list(reroute_rows(body.key))
    if not rows or rows[0][3]!=body.token:
        raise HTTPException(409,detail={'code':'STALE_PREVIEW'})
    row,record,result,_=rows[0]
    return {'outcome':apply_review(body.key,row,record,result,user['account'])}


class ReviewBatch(BaseModel):
    limit:int=Field(default=200,ge=1,le=500)
    force:bool=False
    retry_only:bool=False

@router.post('/review',status_code=202)
def review_pending(body:ReviewBatch,tasks:BackgroundTasks,user=Depends(admin)):
    from .academic_review import model_ready,create_review_job,run_review_job
    if not model_ready():raise HTTPException(503,detail={'code':'MODEL_NOT_CONFIGURED'})
    job=create_review_job(user['account'],body.limit,body.force,retry_only=True) if body.retry_only else create_review_job(user['account'],body.limit,body.force)
    if not job:raise HTTPException(409,detail={'code':'AI_REVIEW_RUNNING'})
    tasks.add_task(run_review_job,job)
    return {'job_id':job,'status':'accepted'}

@router.get('/candidates/{key}/reviews')
def review_history(key:str,user=Depends(admin)):
    from .database import academic_review_events
    e=engine();metadata.create_all(e)
    with e.connect() as c:return {'items':[dict(r,body=json.loads(r['body'])) for r in c.execute(select(academic_review_events).where(academic_review_events.c.candidate_key==key).order_by(academic_review_events.c.created.desc()).limit(50)).mappings()]}


@router.post('/jobs/{job_id}/stop')
def stop_job(job_id:str,user=Depends(admin)):
    recover_jobs()
    with engine().begin() as c:
        row=c.execute(select(academic_jobs).where(academic_jobs.c.id==job_id).with_for_update()).mappings().first()
        if not row:raise HTTPException(404,detail={'code':'TASK_NOT_FOUND'})
        status=row['status']
        if status in ('running','stopping'):
            status='stopping';body=json.loads(row['body']);body.setdefault('stop_requested_at',time.time())
            c.execute(update(academic_jobs).where(academic_jobs.c.id==job_id).values(status=status,body=json.dumps(body,ensure_ascii=False)))
            from sqlalchemy import func
            c.execute(update(academic_runtime).where(academic_runtime.c.job_id==job_id).values(stop_requested=func.coalesce(academic_runtime.c.stop_requested,time.time())))
    return {'job_id':job_id,'status':status}
