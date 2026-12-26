"""Account-scoped immutable export reports, built without model calls."""
from datetime import date, datetime, timezone
import json
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Table, Column, String, Integer, Text, select
from sqlalchemy.dialects.mysql import MEDIUMTEXT
from sqlalchemy.exc import IntegrityError

from .admission import Mode, admit
from .decision_service import build_scan
from .report_evidence import evidence_context
from .report_analysis import interpret
from .report_changes import explain
from .database import engine, metadata
from .market_agent import FIELDS, research
from .markets import Country
from .screening import PRODUCTS, ScreeningRequest, screen_product
from .store import current_user, read_sources

router = APIRouter(prefix='/api/reports', tags=['出海报告'])
reports = Table('report_versions', metadata,
    Column('owner', String(80), primary_key=True),
    Column('series', String(32), primary_key=True),
    Column('version', Integer, primary_key=True),
    Column('title', String(160), nullable=False),
    Column('created', String(40), nullable=False),
    Column('body', Text().with_variant(MEDIUMTEXT(), 'mysql'), nullable=False))


class Request(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True)
    country: Country
    product_type: Literal['vehicle','battery','parts']
    market_year: int = Field(ge=2000, le=date.today().year)
    review_mode: Mode = 'standard'
    business: Literal['一般贸易出口','当地生产投资'] = '一般贸易出口'
    import_month: str | None = Field(default=None, pattern=r'^20[0-9]{2}-(0[1-9]|1[0-2])$')
    origin_document: Literal['unknown','available','unavailable'] = 'unknown'
    business_note: str = Field(default='', max_length=800)
    buyer_ceiling: int | None = Field(default=None, gt=0, le=10**14, strict=True)
    seller_floor: int | None = Field(default=None, gt=0, le=10**14, strict=True)
    currency: Literal['THB','IDR','CNY','USD'] = 'USD'
    price_basis: str = Field(default='', max_length=180)
    series: str | None = Field(default=None, pattern='^[a-f0-9]{32}$')
    scan_revision: str | None = Field(default=None, pattern='^[a-f0-9]{64}$')
    base_version: int | None = Field(default=None, ge=1)


def pricing(q):
    if q.buyer_ceiling is None and q.seller_floor is None:
        return dict(gap=None, advice='尚无双方报价。先核实交付地点和费用范围，再向渠道询价。')
    if not q.price_basis or q.buyer_ceiling is None or q.seller_floor is None:
        return dict(gap=None, advice='补齐双方单价，并确认交付地点和费用范围一致后再比较。')
    gap = q.buyer_ceiling - q.seller_floor
    amount = f'{abs(gap):,} {q.currency}'
    return dict(gap=gap, advice=(f'买方上限比我方底价低 {amount}，先协商成本或交付条件。' if gap < 0 else
        f'双方有 {amount} 的议价空间，确认税费与售后成本后再谈试单。' if gap else
        '买方上限与我方底价相同，没有议价余量。先复核费用。'))


def build(q, rows):
    country, year = q.country, q.market_year
    local = [r for r in rows if r.get('country') == country]
    allowed = admit(local, q.review_mode)
    source = {r['id']:r for r in allowed}
    market = research(allowed, [country], year, [50,50])['markets'][0]
    metrics, refs = [], {}
    def metric(idx, cell, period):
        ids = []
        for item in cell['items'] if cell else []:
            sid = item['id']
            ids.append(sid)
            refs[sid] = {k:source[sid].get(k) for k in
                         ('id','version','title','url','publisher','scope','reviewStatus','admission')}
        return dict(name=FIELDS[idx][0], unit=FIELDS[idx][1], year=period, sources=ids,
                    value=cell['value'] if cell else None, verdict=cell['verdict'] if cell else '无资料')
    for idx in (0,1,4,5,2,6):
        metrics.append(metric(idx, market['cells'][idx], year))
    prior = next((x for x in market['series'] if x['year']==year-1), None)
    previous = metric(0, prior, year-1)
    product = PRODUCTS[q.product_type]
    screening = screen_product(ScreeningRequest(country=country, industry='新能源汽车',
        product=product, product_type=q.product_type, business=q.business,
        import_month=q.import_month, origin_document=q.origin_document, review_mode=q.review_mode), local)
    screening['evidence'] = [{k:r.get(k) for k in ('id','version','publisher','period','title','url','reviewStatus','summary','location')}
                             for r in screening['evidence']]
    sales, growth = metrics[0]['value'], market['growth']
    if sales is None:
        lead = f'{year} 年缺少可用的电动乘用车销量，暂不判断市场规模。'
    else:
        lead = f'{year} 年{country}电动乘用车销量为 {sales:,} 辆'
        if growth is not None:
            lead += f'，同比增长 {growth}%' if growth > 0 else f'，同比下降 {abs(growth)}%' if growth else '，与上年持平'
        lead += '。'
    if q.product_type != 'vehicle':
        lead += '整车数据仅作行业背景，不能推算该商品的需求量。'
    else:
        lead += '销量统计包含插电混动车，不能据此推算本车型销量。'
    if q.business=='当地生产投资':
        recommendation = '先核对投资主体、当地生产工序及项目资格。'
    elif q.product_type=='battery':
        recommendation = '先按电芯、模组或电池包核对归类，再核实客户规格和采购量。'
    elif q.product_type=='parts':
        recommendation = '先列明散件清单和当地装配工序，再核对归类与交付成本。'
    elif sales is None:
        recommendation = '先补齐同口径市场数据与准入依据，再决定是否开发渠道。'
    elif screening['retail_references']:
        recommendation = '可先对照当地在售配置，核实渠道采购价。暂缓承诺含税交付价。'
    else:
        recommendation = '先向当地渠道核实同类车型的价格与售后条件，再测算交付成本。'
    return dict(recommendation=recommendation, inputs=q.model_dump(exclude={'series','base_version','scan_revision'}), model_used=False,
                metrics=metrics, previous_sales=previous, growth=growth, sources=refs,
                summary=lead, screening=screening, pricing=pricing(q))


def load(owner, series, version):
    with engine().connect() as db:
        raw = db.scalar(select(reports.c.body).where(reports.c.owner==owner,
            reports.c.series==series, reports.c.version==version))
    if raw is None:
        raise HTTPException(404,'REPORT_NOT_FOUND')
    return json.loads(raw)


@router.get('')
def history(user=Depends(current_user)):
    with engine().connect() as db:
        return [dict(r) for r in db.execute(select(reports.c.series, reports.c.version,
            reports.c.title, reports.c.created).where(reports.c.owner==user['account'])
            .order_by(reports.c.created.desc())).mappings()]


@router.get('/{series}/{version}')
def read_report(series: str, version: int, user=Depends(current_user)):
    return load(user['account'], series, version)


@router.get('/{series}/{version}/evidence')
def report_evidence(series: str, version: int, user=Depends(current_user)):
    return evidence_context(load(user['account'], series, version))


@router.post('')
def generate(q: Request, user=Depends(current_user)):
    owner = user['account']
    if bool(q.series) != bool(q.base_version):
        raise HTTPException(422,'INCOMPLETE_VERSION')
    old = load(owner,q.series,q.base_version) if q.series else None
    if old and any(old['inputs'][k] != getattr(q,k) for k in
                   ('country','product_type','market_year','business','review_mode')):
        raise HTTPException(422,'NEW_SERIES_REQUIRED')
    if q.business == '当地生产投资' and (q.origin_document!='unknown' or q.import_month
            or q.buyer_ceiling or q.seller_floor or q.price_basis):
        raise HTTPException(422,'IMPORT_FIELDS_NOT_APPLICABLE')
    rows = read_sources()
    if q.scan_revision:
        scan = build_scan([q.country], '新能源汽车', rows, review_mode=q.review_mode)
        if q.scan_revision != scan['markets'][0]['scan_revision']:
            raise HTTPException(409, detail={'code':'SCAN_CHANGED'})
    report = build(q, rows)
    if q.scan_revision:
        report['scan_revision'] = q.scan_revision
    report.update(series=q.series or uuid4().hex, version=(q.base_version or 0)+1,
                  created=datetime.now(timezone.utc).isoformat(),
                  title=f'{q.country} · {PRODUCTS[q.product_type]} · {q.market_year}',
                  changes=[k for k in report['inputs'] if old and old['inputs'][k]!=report['inputs'][k]],
                  updated_sections=[k for k in ('metrics','sources','previous_sales','screening','pricing')
                                    if old and old[k]!=report[k]])
    if old:
        report['impacts'] = explain(old, report)
    try:
        with engine().begin() as db:
            db.execute(reports.insert().values(owner=owner,body=json.dumps(report,ensure_ascii=False,allow_nan=False),
                **{k:report[k] for k in ('series','version','created','title')}))
    except IntegrityError:
        raise HTTPException(409,'VERSION_CONFLICT') from None
    return report


class InterpretationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    confirmed: bool = Field()
    include_note: bool = False
    include_prices: bool = False


@router.get('/{series}/{version}/analysis')
def saved_analysis(series: str, version: int, user=Depends(current_user)):
    return interpret(user['account'], load(user['account'], series, version))


@router.post('/{series}/{version}/analysis')
def generate_analysis(series: str, version: int, options: InterpretationRequest, user=Depends(current_user)):
    if not options.confirmed:
        raise HTTPException(422, detail={'code':'CONFIRMATION_REQUIRED'})
    return interpret(user['account'], load(user['account'], series, version), options)
