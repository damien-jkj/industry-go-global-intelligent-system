"""Admin blind labels, historical decisions and offline threshold replay."""
import json
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import Table, Column, String, Integer, Float, select, insert
from sqlalchemy.exc import IntegrityError
from .database import engine, metadata, discoveries as docs, academic_review_events as events
from .academic_review import fingerprint
from .trust_score import PAPER_THRESHOLD
from .review_validation import metrics
from .update_routes import admin

router=APIRouter(prefix='/api/evaluation',tags=['算法评估'])
labels=Table('evaluation_labels',metadata,Column('event',String(64),primary_key=True),
             Column('label',Integer,nullable=False),Column('actor',String(80),nullable=False),
             Column('note',String(400),nullable=False),Column('created',Float,nullable=False))
V4, V5, V6 = (f'academic-admission-v{i}' for i in (4, 5, 6))
thresholds = {V6: PAPER_THRESHOLD, V5: 70, V4: 60}
versions = tuple(thresholds)


def vetoed(a, version):
    if a.get('blocks') or a.get('flags'):
        return True
    if a['decision'] == 'auto_publish':
        return False
    reason = a.get('reason') or ''
    if version == V4:
        return not reason.startswith('总分未严格超过')
    # A duplicate may have no blocks: it is caught after the models finish.
    # Older V6 decisions used 70. Do not turn a score-only miss into a veto.
    original = a.get('threshold') or thresholds[version]
    return a['score'] >= original or '相同 DOI' in reason or '重复' in reason



class Label(BaseModel):
    label:int=Field(strict=True,ge=0,le=1)
    note:str=Field(default='',max_length=400)


def samples(conn,version):
    seen=set()
    stmt=select(events.c.id,events.c.body,events.c.candidate_key,docs.c.record,docs.c.body_text,
                docs.c.url,labels.c.label,labels.c.note,labels.c.actor).select_from(
        events.join(docs,events.c.candidate_key==docs.c.url_key).outerjoin(labels,labels.c.event==events.c.id)
    ).order_by(events.c.created.desc(),events.c.id)
    for row in conn.execute(stmt).mappings():
        a=json.loads(row['body'])
        key=row['candidate_key']
        if key in seen or a.get('algorithm')!=version or not a.get('model_used') or a.get('score') is None:
            continue
        r=json.loads(row['record'])
        if a.get('input_hash')!=fingerprint(row,r):
            continue
        seen.add(key)
        yield row,r,a


def replay(rows,version):
    if not rows:
        return None
    truth=[dict(id=p['id'],label=p['label']) for p in rows]
    def measure(pred):
        m=metrics(truth,pred)
        m.pop('errors')
        return dict(**m,rate=(m['TP']+m['FP'])/len(rows))
    def simulate(t,omit=None):
        pred=[]
        for p in rows:
            score=p['score']
            if omit:
                parts=[v for k,v in p['parts'].items() if k!=omit and v['value'] is not None]
                score=round(sum(v['value']*v['weight'] for v in parts)/sum(v['weight'] for v in parts),2)
            passed=score>t if version==V4 else score>=t
            auto=passed and not p['blocked']
            pred.append(dict(id=p['id'],decision='auto_publish' if auto else 'manual_required'))
        return measure(pred)
    base=thresholds[version]
    keys=sorted(set(k for p in rows for k,v in p['parts'].items() if v['value'] is not None))
    # An ablation with no remaining weighted evidence has no defined score.
    keys=[k for k in keys if all(any(n!=k and v['value'] is not None and v['weight']>0
                                     for n,v in p['parts'].items()) for p in rows)]
    return dict(actual=measure(rows),thresholds=[dict(t=t,**simulate(t)) for t in range(50,91,5)],
                ablation=[dict(key=k,**simulate(base,k)) for k in keys])


def snapshot(version):
    if version not in versions:
        raise HTTPException(422,'未知算法版本')
    complete=[]
    pending=[]
    with engine().connect() as conn:
        for row,r,a in samples(conn,version):
            if row['label'] is None:
                pending.append(row['id'])
                continue
            score=a['score']
            blocked=vetoed(a,version)
            parts=a.get('components') or {k:dict(value=v['score']/v['max']*100,weight=v['max'])
                                        for k,v in a['dimensions'].items()}
            complete.append(dict(id=row['id'],label=row['label'],actor=row['actor'],note=row['note'],
                title=r['title'],decision=a['decision'],score=score,reason=a['reason'],blocked=blocked,parts=parts))
    result=replay(complete,version)
    for p in complete:
        del p['parts']
    return dict(version=version,threshold=thresholds[version],inclusive=version!=V4,pending=sorted(pending),completed=complete,result=result)


@router.get('')
def overview(version:str=V6,user=Depends(admin)):
    return snapshot(version)


@router.get('/paper/{key}')
def paper(key:str,version:str,user=Depends(admin)):
    if version not in versions:
        raise HTTPException(422,'未知版本')
    with engine().connect() as conn:
        for row,r,a in samples(conn,version):
            if row['id']==key and row['label'] is None:
                return dict(id=key,title=r['title'],abstract=row['body_text'],summary=a['summary'],
                            countries=r.get('countries'),published=r.get('published'),url=row['url'])
    raise HTTPException(409,'样本已更新，请刷新')


@router.post('/paper/{key}')
def submit(key:str,version:str,body:Label,user=Depends(admin)):
    if version not in versions:
        raise HTTPException(422,'未知版本')
    try:
        with engine().begin() as conn:
            if not any(row['id']==key and row['label'] is None for row,_,_ in samples(conn,version)):
                raise HTTPException(409,'样本已更新，请刷新')
            conn.execute(insert(labels).values(event=key,label=body.label,note=body.note.strip(),
                                               actor=user['account'],created=time.time()))
    except IntegrityError:
        raise HTTPException(409,'该样本已标注') from None
    return dict(saved=True)

