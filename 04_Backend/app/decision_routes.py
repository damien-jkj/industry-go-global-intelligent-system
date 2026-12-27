"""Authenticated market research. Scanning is local, analysis is opt-in."""
from typing import Literal
from fastapi import APIRouter,Depends
from pydantic import BaseModel,Field,FiniteFloat,model_validator
from .store import current_user,read_sources
from .decision_service import build_scan,calculate_scenario
router=APIRouter(prefix='/api/decision',tags=['决策实验室'])
from .markets import Country,ISO
from .scope import Industry
from .admission import Mode, admit, mode_for

class Scan(BaseModel):
    countries:list[Country]=Field(min_length=1,max_length=len(ISO))
    industry:Industry
    include_pending:bool=True
    review_mode:Mode|None=None
    focus:str=Field(default='',max_length=200)
    @model_validator(mode='after')
    def unique(self):self.countries=list(dict.fromkeys(self.countries));self.focus=self.focus.strip();return self

class Scenario(BaseModel):
    country:Country
    product:str=Field(min_length=1,max_length=150,pattern=r'.*\S.*')
    period:str=Field(min_length=1,max_length=80,pattern=r'.*\S.*')
    geography:str=Field(min_length=1,max_length=150,pattern=r'.*\S.*')
    coverage:str=Field(min_length=1,max_length=200,pattern=r'.*\S.*')
    unit:str=Field(min_length=1,max_length=60,pattern=r'.*\S.*')
    demand:FiniteFloat=Field(ge=0)
    supply:FiniteFloat=Field(ge=0)
    same_basis:Literal[True]

@router.post('/scan')
def scan(body:Scan,user=Depends(current_user)):
    return build_scan(body.countries,body.industry,read_sources(),body.include_pending,body.focus,mode_for(body))

@router.post('/scenario')
def scenario(body:Scenario,user=Depends(current_user)):
    return calculate_scenario(body.model_dump())


class Analysis(BaseModel):
    strategy:Literal["assisted"]|None=None
    scan_revision: str | None = Field(default=None, pattern='^[a-f0-9]{64}$')
    country:Country
    industry:Industry
    include_pending:bool=True
    review_mode:Mode|None=None
    focus:str=Field(default='',max_length=200)

@router.post('/analyze')
def analyze(body:Analysis,user=Depends(current_user)):
    from types import SimpleNamespace
    from .qa_service import answer_question
    rows=read_sources()
    scan=build_scan([body.country],body.industry,rows,body.include_pending,body.focus,mode_for(body))
    if body.scan_revision and body.scan_revision != scan['markets'][0]['scan_revision']:
        raise HTTPException(409, detail={'code':'SCAN_CHANGED'})
    ids=set(scan['sources'])
    selected=[r for r in rows if r['id'] in ids]
    question=f'针对{body.country}的{body.industry}，分析产业结构与产业链环节、市场规模及增长趋势、需求与可用供给的缺口。企业关注点：{body.focus or "尚未指定细分产品"}。区分数据事实、历史统计、预测和推断；逐项引用资料编号与年份。不能根据论文数量、销量或产能单独断言供不应求。缺同口径供需量时明确不能计算实际缺口。给出可验证的研究判断及补数顺序，不承诺订单或投资收益。'
    answer=answer_question(SimpleNamespace(country=body.country,industry=body.industry,question=question,strategy=body.strategy,review_mode=mode_for(body)),selected,require_target_evidence=True)
    return {'country':body.country,'industry':body.industry,'review_mode':mode_for(body),'include_pending':mode_for(body)!='strict','generated_at':scan['generated_at'],'analysis':answer,'source_versions':{r['id']:r.get('version',1) for r in answer['evidence']}}

from fastapi import BackgroundTasks, HTTPException
from .update_routes import admin
from .market_agent import research, FIELDS
from datetime import date


class Research(Scan):
    year:int=Field(default_factory=lambda:date.today().year-1,ge=2000,le=date.today().year)
    scale:int=Field(default=50,ge=0,le=100)


@router.post('/research')
def market_research(body:Research,user=Depends(current_user)):
    rows=admit(read_sources(),mode_for(body))
    return research(rows,body.countries,body.year,[body.scale,100-body.scale])


class Collect(Research):
    country:Country|None=None
    field:int|None=Field(default=None,ge=0,le=len(FIELDS)-1)


@router.post('/collect',status_code=202)
def collect(body:Collect,tasks:BackgroundTasks,user=Depends(admin)):
    from .academic_routes import Search
    from . import academic_service as svc
    report=market_research(body,user)
    if (body.country is None)!=(body.field is None):
        raise HTTPException(422,'请同时指定国家和指标')
    targets=[p for p in report['plan'] if not body.country or
             (p['country']==body.country and p['field']==body.field)][:3]
    if not targets:
        raise HTTPException(409,'该补采项已经更新，请重新扫描')
    params=Search(countries=[p['country'] for p in targets],industries=[body.industry],
                  from_year=body.year,research_directions=['市场规模与增长'],limit=15,auto_review=False,use_ai=False).model_dump()
    params['research_targets']=[(p['country'],FIELDS[p['field']][2]+' '+str(body.year)) for p in targets]
    params['agent_targets']=[dict(p,metric=FIELDS[p['field']][0],year=body.year) for p in targets]
    job=svc.create_job('crossref',user['account'],params)
    if not job:
        raise HTTPException(409,'Crossref 已有任务在运行')
    tasks.add_task(svc.run_job,job)
    return {'job_id':job}
