"""Evidence-led scans. Counts are coverage, never opportunity or investment scores."""
import math,re
from .admission import admit
from .market_measures import market_context
from .report_evidence import market_revision
from collections import defaultdict
from datetime import datetime,timezone

CHAINS={
 '新能源汽车':[
  ('materials','电池与材料',['电池','锂','镍','battery','batteries','lithium','nickel']),
  ('manufacturing','整车与本地制造',['整车','组装','本地生产','制造','manufactur','assembl','local production','automotive']),
  ('channels','销售与消费需求',['销量','销售','品牌','消费者','购买','sales','brand','consumer','purchase']),
  ('services','充电与配套服务',['充电','售后','回收','charging','after-sales','recycling'])]}

CAPACITY={'电动乘用车销量'}
GAP_WORDS=['缺口','供不应求','短缺','不足','未满足','瓶颈','shortage','unmet demand','bottleneck','supply gap']


def metric_role(m):
    if m.get('role') in ('capacity','structure','growth','demand','supply'):return m['role']
    name=m['metric']
    if '增长' in name or '增速' in name:return 'growth'
    if name in CAPACITY:return 'capacity'
    if '占' in name or '份额' in name or 'share' in name.lower():return 'structure'
    return 'other'


def valid_metric(m):
    return isinstance(m,dict) and isinstance(m.get('metric'),str) and isinstance(m.get('value'),(int,float)) and not isinstance(m['value'],bool) and math.isfinite(m['value']) and m['value']>=0 and all(isinstance(m.get(k),str) and m[k].strip() for k in ('period','unit','basis'))


def trends(metrics):
    groups=defaultdict(list)
    for m in metrics:
        if m['basis']=='预测值' or not re.fullmatch(r'\d{4}',m['period']) or m['role']!='capacity':continue
        groups[(m['source_id'],m['metric'],m['unit'],m['basis'],m.get('coverage',''))].append(m)
    output=[]
    for group_key,values in groups.items():
        values.sort(key=lambda m:m['period'])
        if len(values)<2:continue
        previous,current=values[-2:]
        if previous['period']==current['period'] or previous['value']<=0:continue
        years=int(current['period'])-int(previous['period'])
        output.append({'key':'|'.join(str(v) for v in group_key),'metric':current['metric'],'unit':current['unit'],'basis':current['basis'],'from_period':previous['period'],'to_period':current['period'],'from_value':previous['value'],'to_value':current['value'],'change_pct':round((current['value']/previous['value']-1)*100,2),'annual':years==1,'approximate':bool(previous.get('qualifier') or current.get('qualifier')),'source_ids':[current['source_id']],'points':[{'period':v['period'],'value':v['value']} for v in values]})
    return output


def comparable_gaps(metrics):
    groups=defaultdict(list)
    fields=['comparison_key','product','geography','coverage','quantity_basis']
    for m in metrics:
        if m['role'] not in ('demand','supply') or m['basis']=='预测值' or m.get('qualifier') or not all(m.get(k) for k in fields):continue
        if m['quantity_basis']!='available_quantity':continue
        key=tuple(str(m[k]) for k in fields)+(m['period'],m['unit'],m['basis'])
        groups[key].append(m)
    result=[]
    for values in groups.values():
        demand=[m for m in values if m['role']=='demand'];supply=[m for m in values if m['role']=='supply']
        if len(demand)!=1 or len(supply)!=1:continue
        d,s=demand[0],supply[0]
        result.append({'product':d['product'],'period':d['period'],'unit':d['unit'],'geography':d['geography'],'coverage':d['coverage'],'demand':d['value'],'supply':s['value'],'difference':round(d['value']-s['value'],6),'source_ids':list(dict.fromkeys([d['source_id'],s['source_id']])),'formula':'需求量 − 可用供给量','interpretation':'同口径数量差额；不等于企业可获得订单或投资回报'})
    return result


def source_card(r):
    fields=['admission','id','version','title','country','industry','kind','publisher','published','period','url','scope','reviewStatus','curation','applicableCountries','aiReviewedAt']
    if r.get('reviewStatus')=='已人工复核':
        fields.append('reviewedAt')
    return {**{k:r[k] for k in fields if k in r},'summary':str(r.get('summary',''))[:3000]}


def build_scan(countries,industry,rows,include_pending=True,focus='',review_mode=None):
    review_mode = (review_mode or 'explore') if include_pending else 'strict'
    include_pending = review_mode != 'strict'
    rows = admit(rows, review_mode)
    if industry!='新能源汽车':raise ValueError('INDUSTRY_OUT_OF_SCOPE')
    selected=[r for r in rows if r.get('industry')==industry and (include_pending or r.get('reviewStatus')=='已人工复核')]
    markets=[];index={};actions=[]
    for country in countries:
        direct=[r for r in selected if r.get('country')==country and r.get('industry')==industry]
        context=[r for r in selected if country in r.get('applicableCountries',[])]
        metrics=[]
        for r in direct:
            for pos,m in enumerate(r.get('observations',[])):
                if valid_metric(m):metrics.append({**m,'key':r['id']+':'+str(pos),'role':metric_role(m),'source_id':r['id'],'source_version':r.get('version',1),'review_status':r.get('reviewStatus','待人工复核')})
        structure=[]
        for key,label,words in CHAINS[industry]:
            hits=[r for r in direct if any(w in (' '.join(str(r.get(k,'')) for k in ('title','summary'))+' '+str(r.get('research',{}).get('abstract',''))).casefold() for w in words)]
            structure.append({'key':key,'label':label,'source_ids':[r['id'] for r in hits[:4]],'coverage':len(hits),'status':'有研究线索' if hits else '待补充'})
        capacity=[m for m in metrics if m['role']=='capacity'];shares=[m for m in metrics if m['role']=='structure'];growth=[m for m in metrics if m['role']=='growth']
        gaps=comparable_gaps(metrics)
        signals=[{'source_id':r['id'],'text':r['summary'][:360]} for r in direct if any(w in (str(r.get('title',''))+' '+str(r.get('summary',''))).casefold() for w in GAP_WORDS)][:6]
        limitations=[]
        missing_chains=[s['label'] for s in structure if not s['source_ids']]
        if missing_chains:limitations.append({'dimension':'structure','text':'缺少相关环节资料：'+'、'.join(missing_chains),'needed':'产业协会年报、企业名录、投入产出表或行业增加值分项'})
        if not shares:limitations.append({'dimension':'structure','text':'没有可用结构份额指标，资料映射不能代表完整产业占比','needed':'明确分母、时期和分类的产值／就业／市场份额'})
        if not capacity:limitations.append({'dimension':'capacity','text':'尚无该行业的量化市场容量指标','needed':'同地区、时期、币种与交易范围的新能源汽车销量或销售额'})
        if not gaps:limitations.append({'dimension':'gap','text':'暂无可匹配的需求量与可用供给量，不能计算实际供需缺口','needed':'同产品、地区、时期、单位、覆盖范围与数量口径的需求和可用供给；产能不直接视为供给'})
        limitations.append({'dimension':'comparison','text':'不同国家的新能源汽车销量、注册量与产量不可直接相加或排名','needed':'先核对指标定义、价格口径、交易范围与币种，再比较'})
        annual=[int(m['period']) for m in metrics if m['basis']!='预测值' and re.fullmatch(r'\d{4}',m['period'])]
        latest=max(annual) if annual else None
        if latest and latest<datetime.now().year:limitations.append({'dimension':'freshness','text':f'最新年度指标为 {latest} 年；不能作为当前年份实时行情','needed':'补采最近一期发布值并核对统计口径'})
        useful=set(m['source_id'] for m in metrics)|{i for s in structure for i in s['source_ids']}|{s['source_id'] for s in signals}|{r['id'] for r in context[:4]}
        useful.update(m['source_id'] for m in metrics)
        for r in direct+context:
            if r['id'] in useful:index[r['id']]=source_card(r)
        for item in limitations:
            if item['dimension']!='comparison':actions.append({'id':country+':'+item['dimension']+':'+str(len(actions)),'country':country,**item})
        markets.append({'country':country,'scan_revision':market_revision(country,review_mode,direct+context),'source_count':len(direct),'reviewed_count':sum(r.get('reviewStatus')=='已人工复核' for r in direct),'context_source_ids':[r['id'] for r in context[:4]],'metric_count':len(metrics),'latest_year':latest,'structure':structure,'shares':shares,'capacity':capacity,'growth':growth,'trends':trends(metrics),'gaps':gaps,'market_context':market_context(metrics),'signals':signals,'limitations':limitations,'status':{'structure':'partial' if any(s['source_ids'] for s in structure) or shares else 'missing','capacity':'available' if any(m['basis']!='预测值' for m in capacity) else 'forecast_only' if capacity else 'missing','gap':'available' if gaps else 'signals_only' if signals else 'missing'}})
    return {'review_mode':review_mode,'algorithm':'decision-scan-v1','generated_at':datetime.now(timezone.utc).isoformat(),'industry':industry,'focus':focus,'countries':countries,'include_pending':include_pending,'markets':markets,'sources':index,'actions':actions,'methodology':['扫描只读取已入库资料，候选论文未入库时不参与。','产业链环节为关键词资料映射，不是产业规模或企业完整名录；企业关注点用于记录研究任务，尚不自动判定产品匹配。','同比仅在同来源、同指标、同单位、同数值类型且相邻年度下计算，基期为零不计算；预测值单独显示。','实际供需差额仅对显式标注且同口径的需求和可用供给配对，不用销量减产能、份额或论文数量推算。','未设置投资排名或综合机会分；缺项不按零处理。']}


def calculate_scenario(data):
    difference=round(data['demand']-data['supply'],6)
    return {'type':'user_assumption','inputs':data,'difference':difference,'ratio_pct':round(difference/data['demand']*100,2) if data['demand'] else None,'formula':'需求量 − 可用供给量','interpretation':'假设下需求超过供给' if difference>0 else '假设下供给超过需求' if difference<0 else '假设下供需相等','source_ids':[],'note':'数据来自企业输入，未经外部来源验证；不能作为实际市场缺口或订单预测。'}
