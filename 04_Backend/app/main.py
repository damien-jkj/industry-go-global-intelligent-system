"""Read-only evidence API. No implicit policy approval or model calls."""
import json
from pathlib import Path
from .scope import Industry
from typing import Literal
from fastapi import FastAPI, HTTPException, Query, Depends
from fastapi.middleware.cors import CORSMiddleware
from .screening import ScreeningRequest, screen_product
from .store import read_sources,current_user
from .routes import router
from .update_routes import router as update_router
from .tariff_monitor import notification_window
from .tariff_routes import router as tariff_router
from .discovery_routes import router as discovery_router
from .academic_routes import router as academic_router

DATA = Path(__file__).resolve().parents[1] / 'data' / 'sources.json'
WTO_REFERENCE = json.loads(DATA.with_name('wto_reference.json').read_text('utf8'))
app = FastAPI(title='Go Global Evidence API', version='0.1.0')
app.add_middleware(CORSMiddleware, allow_origins=['http://127.0.0.1:5173','http://localhost:5173'], allow_methods=['GET','POST','PUT'], allow_headers=['Content-Type','Authorization'])

def records():
    return read_sources()

@app.get('/api/health')
def health():
    return {'status':'ok','mode':'curated_snapshot','model_enabled':False}

@app.get('/api/sources')
def sources(country: str | None = None, industry: Industry | None = None,
            review_status: Literal['待人工复核','AI审核通过','已人工复核'] | None = None,
            curation: Literal['ai','manual','rule'] | None = None, kind: Literal['市场数据','政策公告','业务指引','学术研究与行业调查'] | None = None, q: str = Query('',max_length=200),
            page: int = Query(1,ge=1), page_size: int = Query(10,ge=1,le=50)):
    rows=[r for r in records() if (not country or r['country']==country or country in r.get('applicableCountries',[])) and
          (not review_status or r.get('reviewStatus')==review_status) and
          (not industry or r['industry']==industry) and (not kind or r['kind']==kind) and (not curation or r['curation']==curation) and
          (not q.strip() or q.strip().casefold() in (r['title']+' '+r['summary']+' '+r['publisher']+' '+json.dumps(r.get('research',{}),ensure_ascii=False)).casefold())]
    return {'items':rows[(page-1)*page_size:page*page_size], 'total':len(rows),'page':page,'page_size':page_size,'mode':'curated_snapshot'}

@app.get('/api/sources/{source_id}')
def source(source_id: str):
    for row in records():
        if row['id']==source_id:return row
    raise HTTPException(404,detail={'code':'SOURCE_NOT_FOUND'})

@app.post('/api/compliance/screen')
def screen(request: ScreeningRequest,user=Depends(current_user),directory:bool=False):
    rows = records()
    result = screen_product(request, rows)
    # Optional reading notes are never part of the evidence or saved report.
    if directory and result['review_mode']=='standard' and result['scope']=='product_triage':
        lookup = screen_product(request.model_copy(update={'review_mode':'explore'}), rows)
        result['has_historical_schedule'] = bool(lookup.get('tariff_history'))
        if result['has_historical_schedule']:
            result['reference_schedule'] = lookup['tariff_history']
            result['wto_coverage'] = notification_window(request.country, request.import_month)
            result['classification'] = dict(version=WTO_REFERENCE['version'],
                as_of=WTO_REFERENCE['as_of'], products=WTO_REFERENCE['products'],
                coverage=WTO_REFERENCE['markets'][request.country])
        shown = {item['source_id'] for item in result['process_guides'] + result['matched']}
        by_id = {r['id']:r for r in lookup['evidence']}
        result['directory'] = [
            dict(topic=item['topic'],publisher=by_id[item['source_id']]['publisher'],
                 url=item['url'],source_id=item['source_id'],historical=bool(item.get('historical')),
                 key_points=(item.get('note') or {}).get('text') or by_id[item['source_id']].get('summary'),
                 action=(item.get('note') or {}).get('action') or by_id[item['source_id']].get('impact'),
                 locator=(item.get('note') or {}).get('locator') or by_id[item['source_id']].get('location'),
                 start=item['start'], end=item['end'], version=item['version'])
            for item in lookup['matched'] if item['source_id'] not in shown and by_id[item['source_id']]['reviewStatus']=='待人工复核'
        ]
    return result

app.include_router(router)
app.include_router(update_router)
app.include_router(tariff_router)

app.include_router(discovery_router)

from .evaluation import router as evaluation_router
app.include_router(evaluation_router)
app.include_router(academic_router)

from .decision_routes import router as decision_router
from . import statistics_agent
from . import trade_research, notebooks, trade_agents, trade_benchmark
app.include_router(decision_router)

from .reports import router as report_router
app.include_router(report_router)
