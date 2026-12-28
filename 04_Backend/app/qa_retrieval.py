"""Bounded, offline retrieval over the admitted records and dated reference catalogs."""
import re
from dataclasses import dataclass
from .retail import retail_snapshot
from .tariff_history import FILING, ORIGIN

# User language, then narrow evidence terms. These are retrieval hints, not facts.
@dataclass(frozen=True)
class Topic:
    name: str
    ask: str
    evidence: str


TOPICS = (
    Topic('充电站点',r'充电站|充电桩|充电网络|补能设施|充电点|CCS2|CHAdeMO',r'充电网络|公共充电站|充电站点|CCS2|CHAdeMO'),
    Topic('车辆登记', r'上牌|办牌|办行驶证|挂牌|车牌|车辆登记|首次登记|行驶证|BPKB|STNK',
          r'首次登记|车辆登记材料|BPKB|STNK|上牌手续'),
    Topic('进口商资格', r'谁能.*进口|谁能.*进来|进口商|进口资质|进口资格|API[- ]?[UP](?![a-zA-Z0-9])|NIB(?![a-zA-Z0-9])|谁来进口|自己进口',
          r'进口商登记|进口商用途|海关访问权限|API-U|API-P|\bNIB(?![a-zA-Z0-9])'),
    Topic('车辆检测与认证', r'型式|认证|检测|车检|验车|检验|准入|TISI|试验|UN ?R100|SUT(?![a-zA-Z0-9])|SRUT(?![a-zA-Z0-9])',
          r'型式批准|许可检验|车型试验|电驱系统|技术证明|产品认证'),
    Topic('海关估价', r'完税价格|估价|估值|海关.*(?:定价|核价|计价)|CIF(?![a-zA-Z0-9])|到岸价',
          r'关税估价基础|完税价格|海关估价|关税估价|海关计价'),
    Topic('申报时点', r'哪天.*税率|税率.*哪天|申报时点|税率适用|报关日期|税率.*时间|申报日期|PIB(?![a-zA-Z0-9])',
          r'税率适用时点|申报日.*税率|税率.*申报日'),
    Topic('原产资格', r'原产|产地证|E证|E表|表格E|Form\s*E(?![a-zA-Z0-9])|ACFTA|RVC|区域价值|中国[—\-与]?东盟',
          r'原产地资格|原产证明|Form\s*E(?![a-zA-Z0-9])|原产地规则|区域价值成分'),
    Topic('进口关税',r'进口关税|关税|免税|零税|进口税|进口减免|减免税|import duty|tariff',
          r'优惠税率|进口减免|关税优惠|进口激励|进口关税税率|关税减免'),
    Topic('增值税',r'增值税|VAT(?![a-zA-Z0-9])',r'增值税|\bVAT(?![a-zA-Z0-9])'),
    Topic('消费税',r'消费税|excise',r'消费税'),
    Topic('补贴激励',r'补贴|补助|激励|EV\s*3[.]?5',r'补贴|激励|EV3\.5'),
    Topic('进口手续',r'清关|通关|到港.*(?:资料|材料|文件|单据)|过海关|报关材料|进口单证|进口手续|进口文件|随附文件|报关需要',
          r'进口单证|进口流程|随附文件|海关申报|进口申报'),
    Topic('分销渠道',r'分销|经销|代理商|渠道|卖车|找代理|铺货|门店',
          r'经销商|本地渠道|销售渠道|分销|代理商'),
    Topic('售后服务',r'维修|修车|保养|售后|备件|质保|保修|售服',
          r'售后|维修|技术支持|备件|保修'),
    Topic('本地制造',r'组装|建厂|设厂|本地生产|当地生产|本土化|CKD(?![a-zA-Z0-9])|SKD(?![a-zA-Z0-9])',
          r'本地生产|本地产车|本地零部件|整车投资条件|本地制造'),
)
EXPAND = (
    (r'卖不卖得动|市场怎么样|行情如何|好卖吗|卖得怎么样|卖得好不好|卖了几辆|卖得如何|卖得多不多|卖出去多少|卖出多少|市场有多大|销售情况|卖得好吗','销量 趋势'),
    (r'路上有多少|在用的车|存量有多大|在用车数量','保有量'),
    (r'占几成|占了多少|新车里.*多少|新车中.*多少','新车占比'),
    (r'补能设施|充电桩|充电方便|哪里充电|充电点','充电接口'),
    (r'进口了多少钱|进口了多少美元|进口总值','进口额'),
    (r'供不够|供得上|供得过来|还有多少需求没|有多少订单没','供需缺口'),
)
MODELS = {'MG4':r'MG\s*4|名爵\s*4','AION UT':r'AION\s*UT|埃安\s*UT',
          'BYD DOLPHIN':r'海豚|DOLPHIN','BYD ATTO 1':r'ATTO\s*1(?![a-zA-Z0-9])'}
PRICE = r'车贵吗|车多少钱|车型价格|车型.*多少钱|哪款车.*便宜|汽车价格|售价|零售价|价格带|卖多少钱|标价|车价|便宜|在售车型|指导价|竞品价格|竞品车型|同价位|报价对比|车型对比'


def topics_for(q):
    return [t for t in TOPICS if re.search(t.ask,q,re.I)]


def expanded(q):
    return ' '.join([q]+[term for pattern,term in EXPAND if re.search(pattern,q,re.I)])


def price_request(q):
    return bool(re.search(PRICE,q,re.I) or
                (any(re.search(p,q,re.I) for p in MODELS.values()) and re.search('多少钱|价格|价钱|几钱|贵|对比|报价',q)))


def retail(q,country,mode):
    """Use report-visible offers only. Keep model, trim and price basis together."""
    if not price_request(q):return [],[]
    if re.search('二手车|商用车|电池价格|电池售价|摩托车|货车|零部件价格',q):return [],[]
    years=set(re.findall(r'(?<![0-9A-Za-z])20\d{2}(?!\d)',q))
    wanted=[model for model,p in MODELS.items() if re.search(p,q,re.I)]
    found=set()
    pages=[]
    for page in retail_snapshot(country,'vehicle',mode,'一般贸易出口'):
        lines=[];options=[]
        for offer in page['offers']:
            model=offer['model'].upper()
            matched=[key for key in wanted if key in model]
            if wanted and not matched:continue
            if not wanted and re.search('比亚迪|BYD',q,re.I) and 'BYD' not in model:continue
            if not wanted and re.search('特斯拉|TESLA|小鹏|蔚来|理想|问界',q,re.I):continue
            price_date=offer.get('price_date')
            if years and not any(year in (price_date or page['observed_on']) for year in years):continue
            found.update(matched)
            options.append({k:offer.get(k) for k in ('model','trim','amount','price_date')})
            lines.append(f"{offer['model']} · {offer['trim']}　{offer['amount']:,} {page['currency']}"+
                         (f"（{price_date}）" if price_date else ''))
        if not lines:continue
        if re.search('最便宜|哪个版本便宜|最低价',q):
            options.sort(key=lambda offer:offer['amount'])
            lines.insert(0,'该来源列出的配置中价格最低的是 '+options[0]['model']+' · '+options[0]['trim']+'。')
        kind={'promotion':'活动价','list':'官网标价','otr':'上路起价'}[page['price_type']]
        pages.append(dict(offers=options,price_basis=kind,currency=page['currency'],
                          condition=page['condition'],market=page['market'],id='QA-RETAIL-'+page['id'],country=country,industry='新能源汽车',
                          publisher=page['publisher'],url=page['url'],version=page['version'],
                          title=f"{page['publisher']} · {page['market']}{kind}（{page['observed_on']} 采集）",
                          summary='\n'.join(lines+[page['condition']]),kind='市场数据',period=page['observed_on'],
                          reviewStatus='待人工复核',admission='retail_reference'))
    missing=[name for name in wanted if name not in found]
    return pages,missing


def origin_documents(q,country,mode):
    """Reference excerpts only. Do not turn an agreement into a current rate."""
    if (mode!='explore' or country not in FILING or
            not any(t.name=='原产资格' for t in topics_for(q)) or
            re.search('RCEP|电池|零部件|二手|摩托|货车|客车|零件|散件|CKD|SKD',q,re.I)):
        return []
    if not re.search(r'ACFTA|中国[—\-与]?东盟|Form\s*E(?![a-zA-Z0-9])|E证|E表|表格E|从中国|中国出口',q,re.I):
        return []
    if any(y<int(FILING[country]['since'][:4]) for y in map(int,re.findall(r'(?<!\d)20\d{2}(?!\d)',q))):
        return []
    blocks=[]
    if re.search('RVC|整车|乘用车|8703|区域价值|车子|原产地规则',q,re.I):
        blocks.append(('ORIGIN',ORIGIN['sources'],f"{ORIGIN['schedule']} · 税目 {ORIGIN['heading']}。"+
                       ORIGIN['scope']+ORIGIN['condition']))
    guide=FILING[country]
    if re.search(r'提交|补交|迟交|交单|单证|申报|PIB|Form\s*E|E证',q,re.I):
        blocks.append(('FILING',guide['sources'],guide['detail']))
    results=[]
    for key,sources,detail in blocks:
        # Don't expose an excerpt with a broken or absent primary source.
        if not sources or not all(s.get('url','').startswith('https://') for s in sources):continue
        results.append(dict(id=f'QA-ACFTA-{country}-{key}',country=country,industry='新能源汽车',
                            title='中国—东盟协定 · '+('乘用车原产规则' if key=='ORIGIN' else '进口申报说明'),
                            url=sources[0]['url'],references=sources,version=1,summary=detail,
                            kind='业务指引',reviewStatus='待人工复核'))
    return results


# Bounded second hop. Only concepts observed in the first record may trigger it.
LINKS = (
    ('车辆登记', r'车型试验|SUT|SRUT', '车辆检测与认证'),
    ('进口商资格', r'进口商识别|API-U|API-P', '进口商用途'),
    ('进口手续', r'进口商登记|进口商资格|企业识别号', '进口商资格'),
    ('进口关税', r'原产|Form E', '原产资格'),
    ('本地制造', r'补贴|激励', '补贴激励'),
)
PURPOSE=Topic('进口商用途',r'API-U|API-P',r'进口商用途|API-U|API-P')
BY_NAME={t.name:t for t in (*TOPICS,PURPOSE)}


def best_record(q,topic,records,exclude=()):
    """Prefer matching source titles and specialist text over incidental mentions."""
    candidates=[]
    for r in records:
        if r.get('research') or not r.get('summary') or r['id'] in exclude:continue
        title=r.get('title','')
        text=title+' '+r['summary']
        if topic.name=='充电站点':
            if r.get('kind')!='市场数据':continue
            if not re.search('充电站|CCS2|CHAdeMO',r['summary'],re.I):continue
            years=re.findall(r'(?<!\d)20\d{2}(?!\d)',q)
            if years and not any(y in str(r.get('period','')) for y in years):continue
        elif r.get('kind') not in ('业务指引','政策公告'):continue
        if topic.name=='消费税' and '增值税' in title:continue
        if topic.name=='进口关税' and re.search('增值税|消费税',title):continue
        if 'RCEP' in q.upper() and topic.name in ('进口关税','原产资格') and 'RCEP' not in title.upper():continue
        if topic.name=='原产资格' and re.search(r'Form\s*E|E证|E表',q,re.I) and not re.search(r'Form\s*E|ACFTA',text,re.I):continue
        if not re.search(topic.evidence,text,re.I):continue
        primary=bool(re.search(topic.evidence,title,re.I))
        # Match concept overlap and exact codes; retain the original source and scope.
        code_hits=sum(term.lower() in text.lower() for term in set(re.findall(
            r'20\d{2}|API-U|API-P|NIB|PIB|TISI|EV3\.5|Form E|SUT|CCS2|R100',q,re.I)))
        specificity=len(set(re.findall(topic.evidence,text,re.I)))
        score=6*primary+3*code_hits+min(specificity,4)
        if r.get('reviewStatus')=='已人工复核':score+=2
        if re.search('指南|目录|风险',title):score-=2
        if topic.name=='海关估价' and 'CIF' in text:score+=3
        if topic.name=='车辆检测与认证' and '纯电' in q and '纯电' in title:score+=2
        if topic.name=='车辆检测与认证' and '车型试验' in title:score+=2
        if topic.name=='进口商资格' and '进口商登记' in title:score+=3
        if topic.name=='售后服务' and '技术支持' in title:score+=2
        if topic.name=='进口关税' and '优惠税率' in title and 'EV3' not in q:score+=3
        candidates.append((score,primary,r))
    if not candidates:return None,'未匹配'
    _,primary,r=max(candidates,key=lambda item:(item[0],item[1],item[2]['id']))
    return r,('标题匹配' if primary else '摘要补查')


def supporting_documents(q, related, steps):
    """Apply the direct topic/product gates again to already admitted vector hits.

    The primary lookup chooses one record per topic. Another record may cover
    a different condition (e.g. the original incentive tiers vs. a later notice).
    Similarity alone never resolves a missing topic or a product mismatch.
    """
    topics=topics_for(q)
    matched={step['topic'] for step in steps if step.get('source_id')}
    for row in related:
        if row.get('observations') or row.get('research'):
            continue
        if any(t.name in matched and best_record(q,t,[row])[0] for t in topics):
            yield row


def research(q,records,country,mode):
    topics=topics_for(q)
    if re.search('电池单独|单独出口电池|零部件|散件|货车|客车|摩托车|二手车|商用车|装配电池',q):
        return [],[dict(country=country,topic=t.name,stage='商品范围不符',source_id=None) for t in topics]
    if re.search('税费|交哪些税|有哪些税|交什么税',q):
        for name in ['进口关税','消费税','增值税']:
            if BY_NAME[name] not in topics:topics.append(BY_NAME[name])
    matches={};steps=[]
    for topic in topics:
        record,stage=best_record(q,topic,records)
        if record:matches[record['id']]=record
        if not record and topic.name=='充电站点' and not re.search('充电站|站点|CCS2|CHAdeMO',q,re.I):
            continue
        steps.append(dict(country=country,topic=topic.name,stage=stage,
                          source_id=record['id'] if record else None))
    # No query or instruction from documents is ever executed.
    seen={s['topic'] for s in steps}
    for first in list(steps):
        hit=matches.get(first['source_id'])
        if not hit:continue
        for start,trigger,next_topic in LINKS:
            if start!=first['topic'] or next_topic in seen:continue
            if not re.search(trigger,hit['summary'],re.I):continue
            other,_=best_record(q,BY_NAME[next_topic],records,matches)
            if not other:continue
            matches[other['id']]=other
            seen.add(next_topic)
            steps.append(dict(country=country,topic=next_topic,stage='关联补查',
                              via=start,source_id=other['id']))
    for doc in origin_documents(q,country,mode):
        matches[doc['id']]=doc
        if doc['id'].endswith('-ORIGIN'):
            steps=[step for step in steps if step['topic']!='原产资格' or step['source_id']]
        steps.append(dict(country=country,topic=doc['title'],stage='协定资料补查',source_id=doc['id']))
    return list(matches.values()),steps
