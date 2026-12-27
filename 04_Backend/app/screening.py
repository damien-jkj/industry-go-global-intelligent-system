"""Product triage over the curated catalogue. Routing is not legal approval."""
from typing import Literal
from fastapi import HTTPException
from pydantic import BaseModel, Field
from .admission import Mode, admit
from .scope import Industry
from .policy_notes import reading_note
from .process_guides import process_guides
from .retail import retail_snapshot
from .tariff_history import schedule_comparison, vehicle_brief

PRODUCTS = {
    'vehicle': '全新纯电乘用整车',
    'battery': '单独出口的锂离子动力电池',
    'parts': '整车散件',
}


class ScreeningRequest(BaseModel):
    country: str = Field(min_length=1,max_length=80)
    industry: Industry
    product: str = Field(min_length=1,max_length=200,pattern=r'.*\S.*')
    hs: str | None = Field(default=None,pattern=r'^(?:\d{6}|\d{8}|\d{10})$')
    origin: str | None = Field(default=None,min_length=1,max_length=80)
    product_type: Literal['vehicle','battery','parts'] | None = None
    business: Literal['一般贸易出口','当地生产投资'] = '一般贸易出口'
    import_month: str | None = Field(default=None,pattern=r'^20[0-9]{2}-(0[1-9]|1[0-2])$')
    review_mode: Mode | None = None
    dispatch_country: str = Field(default='中国',min_length=1,max_length=80)
    manufacture_country: str | None = Field(default=None,min_length=1,max_length=80)
    origin_document: Literal['unknown','available','unavailable'] = 'unknown'
    form: Literal['CBU','CKD','SKD'] | None = None
    powertrain: str | None = Field(default=None,max_length=40)
    use: str | None = Field(default=None,max_length=50)


# Index only the specific measures described in these seed records. New raw
# snapshots require remapping. Manual review alone does not replace the snapshot.
# country, product, business, topic, first month, final month
INDEX = {
    'BOI-EV35-2023': ('泰国','vehicle','一般贸易出口','整车进口减免窗口','2024-01','2025-12'),
    'BOI-EXCISE-CBU-20261120': ('泰国','vehicle','一般贸易出口','进口整车消费税调整','2027-01',None),
    'TH-DLT-EV-TYPE-2565': ('泰国','vehicle',None,'电驱系统型式批准','2023-01',None),
    'TISI-3026-LICENCE-INDEX': ('泰国','vehicle',None,'车辆技术文件目录',None,None),
    'BOI-GUIDE-2026-EV-STANDARDS': ('泰国','vehicle','当地生产投资','整车投资项目条件',None,None),
    'BOI-GUIDE-2026-MIT': ('泰国','vehicle','当地生产投资','本地零部件额外激励',None,None),
    'BOI-REFRESH-2025': ('泰国','vehicle','当地生产投资','本地生产与登记安排',None,None),
    'CUSTOMS-ACFTA-FORME': ('泰国',None,'一般贸易出口','协定原产证明路径',None,None),
    'RD-IMPORT-VAT-BASE': ('泰国',None,'一般贸易出口','进口增值税计税基础',None,None),
    'RD-VAT-807-2026': ('泰国',None,'一般贸易出口','进口增值税期间','2026-10','2027-09'),
    'TH-GUIDE-CUSTOMS': ('泰国',None,'一般贸易出口','海关申报准备',None,None),
    'ID-EV-PMK10-2024': ('印度尼西亚','vehicle','一般贸易出口','历史整车进口激励','2024-02','2025-12'),
    'ID-TRADE-API-2025': ('印度尼西亚',None,'一般贸易出口','进口方能否转售','2025-08',None),
    'ID-DJBC-NIB': ('印度尼西亚',None,'一般贸易出口','进口商登记与海关访问权限',None,None),
    'ID-DJBC-CIF': ('印度尼西亚',None,'一般贸易出口','进口关税估价基础',None,None),
    'ID-DJBC-PIB': ('印度尼西亚',None,'一般贸易出口','进口申报与税率适用时点',None,None),
    'ID-PM87-BEV': ('印度尼西亚','vehicle','一般贸易出口','纯电整车附加试验','2020-12',None),
    'ID-POLRI-CBU-2021': ('印度尼西亚','vehicle','一般贸易出口','进口整车首次登记','2021-05',None),
    'ID-PM23-TYPE': ('印度尼西亚','vehicle','一般贸易出口','车型试验与车辆证书',None,None),
    'ID-GUIDE-IMPORT': ('印度尼西亚',None,'一般贸易出口','进口单证准备',None,None),
    'ID-GUIDE-CUSTOMS': ('印度尼西亚',None,'一般贸易出口','海关估价风险',None,None),
}

CHECKS = {
    'vehicle': [('整车归类','准备座位数、用途、动力类型及整车规格，核对目的国税目。'),
                ('车型准入','按车型核对技术标准、型式批准与登记办理环节。目录只用于定位原文。')],
    'battery': [('电池归类','提供电芯、模组或电池包形态、用途和规格，单独核对电池税目。'),
                ('运输与安全','准备电池参数和测试资料，按运输方式核对承运条件与当地产品要求。')],
    'parts': [('散件归类','提供装箱清单、拆解程度和分批安排，核对成套或分件归类。'),
              ('装配条件','说明当地装配工序及责任方，分别核查部件与成车要求。')],
}


def profile(q):
    text = q.product.strip()
    if '散件' in text or q.form in ('CKD','SKD'):
        return 'parts'
    if '电池' in text and '整车' not in text:
        return 'battery'
    if text in (PRODUCTS['vehicle'],'纯电乘用整车','纯电乘用车','纯电动车整车'):
        return 'vehicle'
    return q.product_type


def screen_product(q, rows):
    kind = profile(q)
    if (kind and q.product_type and kind != q.product_type) or (
        kind=='vehicle' and (q.powertrain not in (None,'BEV') or q.use not in (None,'passenger'))
    ) or (kind=='battery' and q.form):
        raise HTTPException(422,detail={'code':'INCONSISTENT_PRODUCT'})
    # Legacy requests without a specific category retain the reference-only response.
    mode = q.review_mode or ('standard' if kind else 'explore')
    local = [r for r in rows if r['country']==q.country and r['industry']==q.industry
             and r['kind']!='学术研究与行业调查']
    allowed = admit(local,mode)
    result = dict(conditions=q.model_dump(),review_mode=mode,model_used=False,product_match_verified=False,
                  tariff_rate=None,eligibility=None,gaps=['specific_tariff_classification','current_tariff_rate',
                  'mandatory_certification','shipment_origin_eligibility'])
    if not kind:
        return dict(result,scope='country_industry_reference_only',evidence=allowed,
                    status='needs_verification' if allowed else 'no_evidence')
    result['tariff_history'] = schedule_comparison(q, kind, mode)
    result['retail_references'] = retail_snapshot(q.country, kind, mode, q.business)
    result['process_guides'] = process_guides(local,q,INDEX) if mode == 'standard' else []
    actions = list(CHECKS[kind])
    if q.business=='当地生产投资':
        actions = [('项目范围','列明投资主体、建厂地点、计划产能和投产时间，区分本地制造、组装及进口环节。'),
                   ('生产工序','列出拟在当地完成的工序、外购件及进口件，按产品整理供应商和成本清单。'),
                   ('产品验证',CHECKS[kind][1][1])]
        if q.country == '泰国' and kind == 'vehicle':
            actions = [
                ('投资申请','向泰国投资促进委员会（BOI）确认项目类别。准备投资主体、工厂选址、年产能及投产计划，标出在泰完成的工序。'),
                ('车型技术文件','按拟在泰销售的车型，整理电驱安全、制动和碰撞试验报告，逐项标明测试标准、车型版本和报告缺口。'),
                ('本地零部件','按供应商列出原料产地、采购价值和可提供的证明，单独核算申请本地零部件额外激励的方案。'),
                ('投产与登记','把投产、交付和车辆登记分开排期。若考虑 EV3.5，先核实企业是否参加该计划，再核对生产承诺和登记期限。'),
            ]
    else:
        actions.append(('原产证明',{'available':'核对证明覆盖的商品、批次和协定规则，持有文件不等于优惠合格。',
                                  'unknown':'先向供应商确认制造地和可提供的产地文件。确认前不计优惠。',
                                  'unavailable':'暂不按优惠税率报价，核对可接受的替代证明。'}[q.origin_document]))
        if q.country == '印度尼西亚':
            if kind == 'vehicle':
                actions[1] = ('车型与单车资料','先核对车型试验证书（SUT）覆盖的配置，再按车架编号确认每辆拟上路车辆的登记与 SRUT 办理进度。')
            actions.extend([
                ('进口商资格','向印尼进口商确认企业识别号（NIB）是否具备进口和海关访问功能，另查该商品所需许可。'),
                ('到岸成本','列出货价、运费和保险费，向报关方确认进口申报单（PIB）登记时间和适用税则。'),
            ])
    boundaries = {
        'vehicle':'整车初筛不采用单独电池或散件的归类条件。',
        'battery':'单独出口电池，不沿用整车税目、车辆登记条件或整车专属优惠。',
        'parts':'散件需按拆解和装配情况单独判断，不能直接沿用成车结论。',
    }
    if q.business == '当地生产投资':
        boundaries[kind] = '先确认项目能否申请投资优惠，再核对产品上市条件。测算基准成本时，暂不计入未经确认的激励。'
    matched,excluded,evidence=[],[],[]
    for row in allowed:
        rule=INDEX.get(row['id'])
        if not rule or rule[0]!=q.country or row.get('kind') not in ('政策公告','业务指引'):
            continue
        _,target,business,topic,start,end=rule
        month=q.import_month
        item=dict(source_id=row['id'],version=row.get('version',1),topic=topic,url=row['url'],
                  reviewed=row['reviewStatus']=='已人工复核',start=start,end=end)
        if row.get('snapshotHash'):
            continue
        if target and target!=kind:
            reason='整车专属条目，不能直接套用到'+PRODUCTS[kind]
        elif business and business!=q.business:
            reason='针对'+business+'，与所选业务方式不同'
        elif row['id']=='ID-TRADE-API-2025' and month=='2025-08':
            reason='规定自 2025 年 8 月 29 日起施行，请按实际日期核对当月适用规则'
        elif start and month and month<start:
            reason='计划月份早于条目起始月 '+start
        elif end and month and month>end:
            reason='条目窗口截至 '+end+'，早于计划月份'
        else:
            reason=''
        if mode == 'explore' and (not reason or row['id'] not in {'ID-TRADE-API-2025','ID-POLRI-CBU-2021'}) and (note := reading_note(row)):
            item['note'] = note
        if reason:
            excluded.append(dict(item,reason=reason))
            continue
        if (start or end) and not month:
            detail='补充预计进口月份后再核对时间窗口'
        elif row.get('status')=='历史窗口已结束' or row.get('policyState') in ('历史或失效','草案'):
            detail='仅供历史或草案对照，不能据此计入报价'
        elif 'note' in item:
            detail='计划月份在资料所列期间内，仍需确认实际纳税时间。' if end else '请核对实际交易条件。'
        elif target is None:
            detail='通用办理参考，仍需核对具体商品和交易条件'
        else:
            detail='需核对适用主体、实施条款和产品条件'
        if 'note' in item:
            detail = (detail + ' ' if start or end else '') + item['note']['action']
        if row.get('status')=='历史窗口已结束' or row.get('policyState') in ('历史或失效','草案'):
            item['historical'] = True
        matched.append(dict(item,reason=detail))
        evidence.append(row)
    result['vehicle_brief'] = vehicle_brief(q, result['tariff_history'], matched)
    result['conditions'].update(product_type=kind,review_mode=mode)
    return dict(result,scope='product_triage',profile=PRODUCTS[kind],boundary=boundaries[kind],
                status='needs_verification' if matched else ('reference_only' if result['process_guides'] else 'no_evidence'),
                checklist=[dict(title=t,action=a) for t,a in actions],
                evidence=evidence,matched=matched,excluded=excluded)
