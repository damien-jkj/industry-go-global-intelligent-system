"""Personal, append-only research notes and data coverage."""
import io
import json
import time
import uuid
from zipfile import ZipFile, ZIP_DEFLATED
from xml.sax.saxutils import escape

from fastapi import Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import Table, Column, String, Float, Text, select
from .database import engine, metadata
from .decision_routes import router
from .store import current_user
from .trade_research import load, catalog, detail

books=Table('market_notebooks',metadata,
    Column('id',String(32),primary_key=True),Column('owner',String(100),index=True),
    Column('title',String(160)),Column('created',Float(53)),Column('content',Text))


class Note(BaseModel):
    title:str=Field(min_length=1,max_length=150,pattern=r'\S')
    body:str=Field(min_length=1,max_length=13000,pattern=r'\S')
    bars:dict[str,float]=Field(default_factory=dict,max_length=20)


@router.get('/notebooks')
def recent(user=Depends(current_user)):
    with engine().connect() as c:
        query=select(books.c.id,books.c.title,books.c.created).where(
            books.c.owner==user['account']).order_by(books.c.created.desc())
        return list(c.execute(query).mappings())


@router.post('/notebooks')
def save(note:Note,user=Depends(current_user)):
    key=uuid.uuid4().hex
    if any(len(k)>50 or not 0<=v<1e18 for k,v in note.bars.items()):
        raise HTTPException(422,'无效图表')
    with engine().begin() as c:
        c.execute(books.insert().values(id=key,owner=user['account'],title=note.title,
            created=time.time(),content=note.model_dump_json()))
    return {'id':key}


@router.get('/notebooks/{key}')
def read_note(key:str,user=Depends(current_user)):
    with engine().connect() as c:
        data=c.execute(select(books.c.content).where(
            books.c.id==key,books.c.owner==user['account'])).scalar()
    if not data:raise HTTPException(404)
    return json.loads(data)


@router.post('/export-word')
def word(note:Note,user=Depends(current_user)):
    stream=io.BytesIO()
    lines=[note.title,*note.body.splitlines()]
    if note.bars:
        lines+=['进口额（美元）',*(f'{k}    {v:,.2f}' for k,v in note.bars.items())]
    def paragraph(line):
        text=escape(''.join(x for x in line if x.isprintable() or x=='\t'))
        return f'<w:p><w:r><w:t xml:space="preserve">{text}</w:t></w:r></w:p>'
    with ZipFile(stream,'w',ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        z.writestr('word/document.xml','<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'+''.join(map(paragraph,lines))+'</w:body></w:document>')
    return Response(stream.getvalue(),media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document')


@router.get('/trade/overview')
def overview(user=Depends(current_user)):
    version,source,names,index=load()
    markets={}
    coverage={}
    issues=[]
    for code,(name,region,x,y,_) in catalog.items():
        series={}
        for year in range(2017,2026):
            annual=index.get((code,str(year)),{})
            if annual:
                series[year]=[annual.get(k,(None,))[0] for k in (0,156)]
        markets[code]=[name,region,x,y,series]
        coverage[code]={}
        for year in range(2023,2026):
            months=[index.get((code,f'{year}{m:02}'),{}).get(0,(None,))[0] for m in range(1,13)]
            missing=[i+1 for i,v in enumerate(months) if v is None]
            total=series.get(year,[None])[0]
            coverage[code][year]=dict(missing=missing,
                mismatch=bool(not missing and total is not None and abs(sum(months)-total)>max(1,total*.05)))
        d=detail(code,2025,names,index)
        reasons=[]
        if not d['total']:reasons.append('缺有效年度总额')
        elif d['cn'] is None:reasons.append('缺中国来源金额')
        elif d['cn']>d['total']:reasons.append('来源金额超过总额')
        if d['deviation'] is not None and abs(d['deviation'])>.05:reasons.append('月度合计与年度差异超过 5%')
        missing=d['months'].count(None)
        if missing:reasons.append(f'缺 {missing} 个月')
        if reasons:issues.append(dict(code=code,name=name,reasons=reasons))
    return dict(version=version,source=source,markets=markets,issues=issues,coverage=coverage,
                count=sum(len(x) for x in index.values()),year=2025)
