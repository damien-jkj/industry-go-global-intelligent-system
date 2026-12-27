"""Admin discovery configuration, execution and review of newly found documents."""
import json,time
from datetime import datetime,timezone
from typing import Literal
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from .scope import candidate_scope,candidate_record,in_scope
from sqlalchemy import select,update,insert
from .database import engine,metadata,watches,discoveries,sources,revisions
from .update_routes import admin,Schedule
from .refresh_service import ensure_watch
from .discovery_service import FEEDS,scan,canonical_url,COUNTRIES,TOPICS
router=APIRouter(prefix='/api/discovery',tags=['官方栏目发现'])

@router.get('/feeds')
def feeds(user=Depends(admin)):
    e=engine();metadata.create_all(e)
    with e.connect() as c:state={r['source_id']:dict(r) for r in c.execute(select(watches)).mappings()}
    return {'items':[dict(f,watch=state.get(f['id'],{'enabled':0,'interval_hours':168,'next_due':None,'last_checked':None})) for f in FEEDS]}

@router.put('/feeds/{feed_id}/schedule')
def plan(feed_id:str,body:Schedule,user=Depends(admin)):
    if feed_id not in {f['id'] for f in FEEDS}:raise HTTPException(404,detail={'code':'FEED_NOT_FOUND'})
    if body.enabled and any(f['id']==feed_id and f.get('access_mode')=='manual' for f in FEEDS):raise HTTPException(422,detail={'code':'SOURCE_MANUAL_ONLY'})
    ensure_watch(feed_id)
    with engine().begin() as c:c.execute(update(watches).where(watches.c.source_id==feed_id).values(enabled=int(body.enabled),interval_hours=body.interval_hours,next_due=time.time()))
    return {'ok':True,'worker_required':True}

from .markets import Country
class DiscoveryFilters(BaseModel):
    countries:list[Country]=Field(default_factory=list,max_length=len(COUNTRIES))
    industries:list[Literal['新能源汽车']]=Field(default_factory=list,max_length=2)
    min_text_chars:int=Field(default=120,ge=80,le=5000)
    min_score:int=Field(default=30,ge=0,le=100)
    require_quantitative:bool=False
    prefer_market:bool=True

class Scan(BaseModel):
    feed_id:str=Field(max_length=100)
    use_ai:bool=True
    filters:DiscoveryFilters=Field(default_factory=DiscoveryFilters)
@router.post('/scan')
def run(body:Scan,user=Depends(admin)):
    try:return scan(body.feed_id,user['account'],body.use_ai,filters=body.filters.model_dump())
    except ValueError:raise HTTPException(404,detail={'code':'FEED_NOT_FOUND'}) from None

@router.get('/candidates')
def pending(state:Literal['pending','published','rejected']='pending',user=Depends(admin)):
    e=engine();metadata.create_all(e)
    with e.connect() as c:
        return {'items':[dict(r,record=candidate_record(json.loads(r['record']))) for r in c.execute(select(discoveries).where(discoveries.c.status==state,~discoveries.c.feed_id.like('academic:%'),candidate_scope(discoveries.c.record)).order_by(discoveries.c.created.desc()).limit(100)).mappings()]}

class Decision(BaseModel):
    action:Literal['publish','reject']
    title:str=Field(default='',max_length=500)
    country:str=Field(default='',max_length=80)
    industry:str=Field(default='',max_length=80)
    kind:Literal['市场数据','政策公告','业务指引','学术研究与行业调查']='市场数据'
    published:str=Field(default='',max_length=100)
    summary:str=Field(default='',max_length=3000)
    period:str=Field(default='',max_length=500)
    scope:str=Field(default='',max_length=3000)
    policy_state:Literal['','现行','尚未生效','历史或失效','草案','有效性待核']=''
    confirmed:bool=False
    verified_excerpt:str=Field(default='',max_length=12000)

@router.post('/candidates/{key}/decision')
def decide(key:str,body:Decision,user=Depends(admin)):
    e=engine()
    with e.begin() as c:
        item=c.execute(select(discoveries).where(discoveries.c.url_key==key).with_for_update()).mappings().first()
        if not item:raise HTTPException(404,detail={'code':'CANDIDATE_NOT_FOUND'})
        if item['status']!='pending':raise HTTPException(409,detail={'code':'ALREADY_REVIEWED'})
        source_id=None
        if body.action=='publish':
            academic=item['feed_id'].startswith('academic:')
            if not body.confirmed or (body.country not in COUNTRIES and not (academic and body.country=='区域研究')) or body.industry not in TOPICS or not all(s.strip() for s in (body.title,body.published,body.summary,body.period,body.scope)):
                raise HTTPException(422,detail={'code':'REVIEW_FIELDS_REQUIRED'})
            info=json.loads(item['record'])
            if not in_scope(info):raise HTTPException(422,detail={'code':'INDUSTRY_OUT_OF_SCOPE'})
            if info.get('researchOnly') and body.kind!='学术研究与行业调查':raise HTTPException(422,detail={'code':'RESEARCH_KIND_REQUIRED'})
            if academic and len((body.verified_excerpt.strip() or item['body_text']).strip())<80:raise HTTPException(422,detail={'code':'RESEARCH_EVIDENCE_REQUIRED'})
            from .academic_service import doi as normalise_doi
            academic_doi=normalise_doi(info.get('research',{}).get('doi')) if academic else ''
            known=c.execute(select(sources).with_for_update()).mappings().all()
            if any((academic_doi and normalise_doi(json.loads(r['body']).get('research',{}).get('doi'))==academic_doi) or canonical_url(json.loads(r['body'])['url'])==canonical_url(item['url']) or json.loads(r['body']).get('snapshotHash')==item['body_hash'] for r in known):
                raise HTTPException(409,detail={'code':'DUPLICATE_PUBLISHED_SOURCE'})
            info=json.loads(item['record']);source_id='DISC-'+key[:32]
            record={'id':source_id,'country':body.country,'industry':body.industry,'kind':body.kind,'title':body.title.strip(),'publisher':info['publisher'],'published':body.published.strip(),'period':body.period.strip(),'status':'人工复核入库','summary':body.summary.strip(),'scope':body.scope.strip(),'impact':'按已复核资料期间与范围使用，不代表实时行情或商品准入结论。','location':'由官方栏目发现；原文见来源链接','url':item['url'],'curation':'ai' if item['model_used'] else 'manual','reviewStatus':'已人工复核','reviewedAt':datetime.now(timezone.utc).date().isoformat(),'delivery':'官方栏目采集，经人工复核入库','snapshotHash':item['body_hash'],'checkedAt':item['created'],'discoveredFrom':info['listing_url']}
            if body.kind=='政策公告' and not academic:
                if not body.policy_state or (body.policy_state=='现行' and any(
                        s.strip() in ('未载明','未核验','待核实','未知','不详') for s in (body.published,body.period,body.scope))):
                    raise HTTPException(422,detail={'code':'POLICY_STATUS_REQUIRED'})
                record['policyState']=body.policy_state
                record['scope']='政策状态（复核时）：'+body.policy_state+'。'+body.scope.strip()
                if body.policy_state!='现行':
                    record['summary']='【'+body.policy_state+'，不可作为现行要求】'+body.summary.strip()
            for name in ('collectionFilter','sourceCategory','sourceName','pageTrust'):
                if info.get(name):record[name]=info[name]
            if info.get('researchOnly'):record.update(research=dict(info['research'],studyPeriod=body.period.strip(),limitations=body.scope.strip()),kind='学术研究与行业调查')
            if academic:
                research=dict(info['research'])
                if info.get('aiReview'):record['aiReview']=info['aiReview']
                if body.verified_excerpt.strip():research.update(abstract=body.verified_excerpt.strip(),evidenceLevel='reviewed_excerpt',access='复核人补充并核验的原文节选；不代表已解析全文')
                research['studyPeriod']=body.period.strip()
                record.update(kind='学术研究与行业调查',research=research,location='学术索引摘要 / 人工核对的原文节选',delivery='学术 API 发现，经人工复核入库',abstractHash=item['body_hash'])
                record.pop('snapshotHash',None)
                if body.country=='区域研究':record['applicableCountries']=info['countries']
            payload=json.dumps(record,ensure_ascii=False)
            c.execute(insert(sources).values(id=source_id,version=1,body=payload))
            c.execute(insert(revisions).values(id=source_id,version=1,body=payload,actor=user['account'],created=time.time()))
        c.execute(update(discoveries).where(discoveries.c.url_key==key).values(status='published' if source_id else 'rejected',published_id=source_id,reviewer=user['account'],reviewed=time.time()))
    return {'ok':True,'source_id':source_id}
