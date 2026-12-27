from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field

from .tariff_collect import FEEDS
from .tariff_monitor import status, impact, claim, sync, acknowledge
from .reports import load
from .store import current_user
from .update_routes import admin

router = APIRouter(prefix='/api', tags=['关税资料核验'])


@router.get('/updates/tariffs')
def overview(user=Depends(admin)):
    return status()


@router.post('/updates/tariffs/{key}/check',status_code=202)
def check(key:str,tasks:BackgroundTasks,user=Depends(admin)):
    if key not in FEEDS:
        raise HTTPException(404,'UNKNOWN_FEED')
    started=claim(key)
    if started is None:
        raise HTTPException(409,'RECENT_OR_RUNNING')
    tasks.add_task(sync,key,started)
    return {'queued':True}


class Receipt(BaseModel):
    digest:str=Field(pattern='^[0-9a-f]{64}$')


@router.post('/updates/tariffs/{key}/seen')
def mark(key:str,body:Receipt,user=Depends(admin)):
    if key not in FEEDS or not acknowledge(key,body.digest,user['account']):
        raise HTTPException(409,'STALE_SAMPLE')
    return {'seen':True}


@router.get('/reports/{series}/{version}/source-changes')
def report_alerts(series:str,version:int,user=Depends(current_user)):
    return impact(load(user['account'],series,version))
