from datetime import datetime, timezone
import json,os,hashlib,secrets,time
import httpx
from fastapi import APIRouter,Depends,HTTPException,Header
from pydantic import BaseModel,Field,field_validator
from .scope import Industry
from typing import Literal
from .store import db,current_user,reviewer,read_sources
router=APIRouter(prefix='/api')
class Login(BaseModel):
    account:str=Field(min_length=1,max_length=80)
    password:str=Field(min_length=1,max_length=200)
@router.post('/auth/login')
def login(body:Login):
    c=db()
    try:
        row=c.execute('SELECT * FROM users WHERE account=?',(body.account,)).fetchone()
        salt=row['salt'] if row else 'unknown-user-salt'
        digest=hashlib.scrypt(body.password.encode(),salt=salt.encode(),n=16384,r=8,p=1).hex()
        if not row or not secrets.compare_digest(digest,row['hash']):raise HTTPException(401,detail={'code':'INVALID_CREDENTIALS'})
        token=secrets.token_urlsafe(32);c.execute('INSERT INTO sessions VALUES(?,?,?)',(hashlib.sha256(token.encode()).hexdigest(),row['account'],time.time()+3600));c.commit()
        return {'token':token,'expires_in':3600,'user':{'account':row['account'],'role':row['role'],'name':row['account']}}
    finally:c.close()
@router.get('/auth/me')
def me(user=Depends(current_user)):return user
@router.post('/auth/logout')
def logout(user=Depends(current_user),authorization:str=Header()):
    c=db()
    try:c.execute('DELETE FROM sessions WHERE token_hash=?',(hashlib.sha256(authorization[7:].encode()).hexdigest(),));c.commit()
    finally:c.close()
    return {'ok':True}
class Revision(BaseModel):
    expected_version:int=Field(ge=1)
    summary:str=Field(min_length=1,max_length=3000,pattern=r'.*\S.*')
    reviewStatus:str=Field(pattern='^(待人工复核|已人工复核)$')
@router.put('/sources/{source_id}')
def revise(source_id:str,body:Revision,user=Depends(reviewer)):
    c=db()
    try:
        row=c.source_for_update(source_id)
        if not row:raise HTTPException(404,detail={'code':'SOURCE_NOT_FOUND'})
        if row['version']!=body.expected_version:raise HTTPException(409,detail={'code':'VERSION_CONFLICT'})
        data=json.loads(row['body'])
        reviewed=body.reviewStatus=='已人工复核'
        data.update(summary=body.summary.strip(), reviewStatus=body.reviewStatus,
                    reviewedAt=datetime.now(timezone.utc).isoformat() if reviewed else None)
        version=row['version']+1
        payload=json.dumps(data,ensure_ascii=False)
        c.execute('UPDATE sources SET version=?,body=? WHERE id=?',(version,payload,source_id));c.execute('INSERT INTO revisions VALUES(?,?,?,?,?)',(source_id,version,payload,user['account'],time.time()));c.commit();return dict(data,version=version)
    finally:c.close()
@router.get('/sources/{source_id}/versions')
def versions(source_id:str,user=Depends(reviewer)):
    c=db()
    try:rows=c.execute('SELECT * FROM revisions WHERE id=? ORDER BY version DESC',(source_id,)).fetchall();return {'items':[{'version':r['version'],'actor':r['actor'],'created':r['created'],'record':json.loads(r['body'])} for r in rows]}
    finally:c.close()
class ConversationMessage(BaseModel):
    role:Literal['user','assistant']
    content:str=Field(min_length=1,max_length=2000,pattern=r'.*\S.*')

from .admission import Mode

class Question(BaseModel):
    planning:bool=False
    semantic:bool=False
    strategy:Literal['lookup','assisted','legacy']='legacy'
    include_pending:bool=True
    review_mode:Mode|None=None
    country:str=Field(default='',max_length=80)
    industry:Industry
    question:str=Field(min_length=1,max_length=2000)
    history:list[ConversationMessage]=Field(default_factory=list,max_length=6)

    @field_validator('history')
    @classmethod
    def completed_turns(cls,value):
        if len(value)%2 or any(m.role!=('user' if i%2==0 else 'assistant') for i,m in enumerate(value)):
            raise ValueError('history must contain completed user/assistant pairs')
        return value

@router.post('/qa')
def qa(body:Question,user=Depends(current_user)):
    from .qa_service import answer_question
    rows=read_sources()
    if body.strategy!='legacy':
        from .qa_tools import assist
        return assist(body,rows)
    if not body.country.strip():
        raise HTTPException(422, '请指定目标市场')
    return answer_question(body,rows)

@router.get('/model/status')
def status(user=Depends(current_user)):
    from .qa_service import model_status, qa_key, qa_profile
    from .semantic import installed
    return dict(model_status(),qa_available=bool(qa_key()),qa_model=qa_profile()[0],qa_thinking=qa_profile()[1],semantic_available=installed())

@router.post('/sources/import-seed')
def import_bundled_sources(user=Depends(reviewer)):
    from .import_seed import import_seed
    return import_seed()
