"""Bounded Comtrade repair with auditable hand-offs and immutable base data."""
import json
import math
import time
import uuid
from collections import Counter, defaultdict
from threading import Lock

import httpx
from fastapi import Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import Column, Float, String, Table, Text, insert, select, update
from sqlalchemy.exc import IntegrityError

from .database import metadata, engine
from .decision_routes import router
from .extra_feeds import TRADE
from .trade_research import Plan, catalog, evaluate, load, repairs, snapshot, DATA
from .update_routes import admin

REPORTERS = json.loads((DATA.parent/'trade_reporters.json').read_text('utf8'))
runs = Table('agent_repair_runs', metadata,
    Column('id',String(32),primary_key=True), Column('created',Float(53),index=True),
    Column('owner',String(100)),Column('state',String(24)),Column('log',Text))
gate=Lock()


class Job(BaseModel):
    plan:Plan
    batch:str|None=None
    version:str|None=None


def gaps(plan,index):
    tasks=defaultdict(list)
    for code,(_,area,*_) in catalog.items():
        if plan.region not in ('全球',area):continue
        missing=[]
        for year in range(plan.year-3,plan.year+1):
            annual=index.get((code,str(year)),{})
            for k in ([0,156] if year>=plan.year-1 else [0]):
                if k not in annual:missing.append(f'{year}-{k}')
        for key in missing:
            tasks[key].append((code,len(missing)==1))
        if plan.year>=2023 and 0 in index.get((code,str(plan.year)),{}):
            for m in range(1,13):
                period=f'{plan.year}{m:02}'
                if 0 not in index.get((code,period),{}):
                    tasks[period+'-0'].append((code,False))
    result=[]
    for key,entries in tasks.items():
        period,k=key.split('-')
        result.append(dict(key=key,period=period,partner=int(k),codes=[x[0] for x in entries],
                           near=sum(x[1] for x in entries)))
    return sorted(result,key=lambda t:(-t['near'],len(t['period']),-len(t['codes']),-int(t['period'])))


def collect(task):
    period=task['period']
    return TRADE.format(year=period).replace('partnerCode=0','partnerCode='+str(task['partner'])).replace(
        '/C/A/','/C/M/' if len(period)==6 else '/C/A/')


def validate(task,rows,index):
    if not isinstance(rows,list) or len(rows)>=500 or not all(isinstance(r,dict) for r in rows):
        raise ValueError('invalid batch')
    codes=[REPORTERS.get(str(r.get('reporterCode'))) for r in rows]
    counts=Counter(codes)
    period,k=task['period'],task['partner']
    rejected={}
    accepted=[]
    for r,code in zip(rows,codes):
        if code not in task['codes']:continue
        amount=r.get('primaryValue')
        fields=('cmdCode','flowCode','partner2Code','customsCode','motCode','period','partnerCode','freqCode')
        if counts[code]>1:rejected[code]='重复报告方'
        elif tuple(r.get(f) for f in fields)!=('870380','M',0,'C00',0,period,k,'A' if len(period)==4 else 'M'):
            rejected[code]='统计口径不符'
        elif type(amount) not in (int,float) or not 0<=amount<1e17 or not math.isfinite(amount):
            rejected[code]='金额无效'
        elif k in index.get((code,period),{}):rejected[code]='已有值'
        else:
            annual=index.get((code,period[:4]),{})
            total=annual.get(0,(None,))[0]
            months=[index.get((code,period[:4]+f'{m:02}'),{}).get(0,(None,))[0] for m in range(1,13)]
            if len(period)==6:months[int(period[-2:])-1]=amount
            elif k==0:total=amount
            cn=amount if k==156 else annual.get(156,(0,))[0]
            if total is None:rejected[code]='缺全球总额，暂不能核对'
            elif cn>total:rejected[code]='中国来源高于总额'
            elif None not in months and abs(sum(months)-total)>max(1,total*.05):
                rejected[code]='月度合计与全年差异超过 5%'
            else:accepted.append((code,round(amount,3)))
    return accepted,rejected


def summary(plan,index,names):
    result=evaluate(plan,index,names)
    return dict(eligible=result['eligible'],top=[r['name'] for r in result['items'][:5]],
                gaps=sum(len(t['codes']) for t in gaps(plan,index)))


@router.post('/agents/plan')
def prepare(plan:Plan,user=Depends(admin)):
    version,_,names,index=load()
    tasks=gaps(plan,index)
    # Each request covers all reporters. Prefer another table after an empty response.
    with engine().connect() as db:
        recent=db.execute(select(runs.c.log).where(
            runs.c.state=='无新增', runs.c.created>time.time()-86400)).scalars()
        seen={record['batch'] for record in map(json.loads,recent)
              if record['version']==version and record['plan']['region'] in ('全球',plan.region)}
    for task in tasks:
        task['checked']=task['key'] in seen
    tasks.sort(key=lambda t:t['checked'])
    return dict(version=version,tasks=tasks,before=summary(plan,index,names))


@router.get('/agents/history')
def history(user=Depends(admin)):
    with engine().connect() as db:
        rows=db.execute(select(runs).order_by(runs.c.created.desc()).limit(30)).mappings()
        return [dict(**{k:r[k] for k in ('id','owner','created')},
                     state='未确认' if r.state=='运行中' and time.time()-r.created>120 else r.state,
                     **json.loads(r.log)) for r in rows]


@router.post('/agents/run')
def execute(job:Job,user=Depends(admin)):
    if not gate.acquire(blocking=False):raise HTTPException(409,'已有补采任务正在运行')
    try:
        version,_,names,index=load()
        if version!=job.version:raise HTTPException(409,'数据版本已更新，请重新检查缺口')
        tasks=gaps(job.plan,index)
        task=next((t for t in tasks if t['key']==job.batch),None)
        if not task:raise HTTPException(422,'请先选择仍有缺口的任务')
        key=uuid.uuid4().hex
        base=snapshot()[0]
        url=collect(task)
        entry=dict(plan=job.plan.model_dump(),batch=task['key'],url=url,version=version,
                   before=summary(job.plan,index,names),events=['决策 · 定位 '+str(len(task['codes']))+' 个缺值市场'])
        def save(state):
            with engine().begin() as db:
                db.execute(update(runs).where(runs.c.id==key).values(state=state,log=json.dumps(entry,ensure_ascii=False)))
        with engine().begin() as db:
            last=db.execute(select(runs.c.created).order_by(runs.c.created.desc()).limit(1)).scalar()
            if last and time.time()-last<15:raise HTTPException(429,'请至少间隔 15 秒再请求联合国接口')
            db.execute(insert(runs).values(id=key,owner=user['account'],created=time.time(),state='运行中',log=json.dumps(entry)))
        try:
            rows=httpx.get(url,timeout=18).raise_for_status().json()['data']
            accepted,rejected=validate(task,rows,index)
            entry.update(rejected=rejected,unreported=len(task['codes'])-len(accepted)-len(rejected))
            entry['events'].extend([f'采集 · 接口返回 {len(rows)} 行，目标市场未报 {entry["unreported"]} 个',
                f'质量 · 通过 {len(accepted)} 个，拦截 {len(rejected)} 个'])
            save('运行中')
            if accepted:
                if snapshot()[0]!=base:raise ValueError('changed')
                with engine().begin() as db:
                    db.execute(insert(repairs),[dict(version=base,market=code,period=task['period'],
                        partner=task['partner'],usd=value,job=key) for code,value in accepted])
            entry['added']=[c for c,_ in accepted]
            new,_,names,index=load()
            entry.update(after=summary(job.plan,index,names),new_version=new)
            entry['events'].append('决策 · 已按原条件复评，未报数据保留为空')
            save('已补采' if accepted else '无新增')
            return entry
        except Exception as exc:
            reason=('HTTP '+str(exc.response.status_code) if isinstance(exc,httpx.HTTPStatusError)
                    else '网络或超时' if isinstance(exc,httpx.RequestError)
                    else '写入冲突' if isinstance(exc,IntegrityError) else '返回格式、快照或数据库异常')
            entry['events'].append('中断 · '+reason)
            save('中断')
            raise HTTPException(502,reason) from None
    finally:
        gate.release()
