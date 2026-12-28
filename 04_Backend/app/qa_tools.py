"""Local evidence tools and explicitly requested single-market model analysis."""
import re
from collections import defaultdict
from datetime import date
from .admission import admit, mode_for
from .decision_service import valid_metric, comparable_gaps, metric_role
from .markets import ISO
from .qa_pipeline import EvidenceBundle, common_period
from .qa_guidance import lookup_guide
from .th_registrations import lookup as registrations
from .qa_retrieval import MODELS, expanded, topics_for, research, retail, price_request, supporting_documents
from .qa_service import GROUPS, conversation_context, prepare_question, retrieve

from .market_measures import SALES, SHARE, STOCK, POINTS, IMPORTS, UNITS, YEAR, series, display

# Match the denominator before looking for a separate sales-volume request.
SALES_SHARE = r'新车(?:销售量?|销量)?(?:的)?(?:占比|份额|比例)|(?:销售量?|销量)的?(?:占比|份额)|占新车(?:销售量?|销量)?'
# A sold *sample* is the denominator, not another request for annual sales.
PER_HUNDRED = re.compile(
    r'(?:每\s*(?:(?:卖出(?:去)?|卖掉|卖|售出|销售)(?:的)?)?\s*(?:100|一?百)\s*[辆台]\s*新车'
    r'|(?<!\d)(?:100|一?百)\s*[辆台]\s*新车(?:当中|里面|中|里))')
SAMPLE_COUNT = re.compile(
    r'(?:当中|里面|中|里)?[，,\s]*(?:其中)?(?:电(?:动(?:乘用|汽)?)?车|新能源(?:汽)?车)?'
    r'(?:大约|大概|约)?[有占]?(?:(?:多少|几)\s*[辆台]|多少(?=是))')
MATCH = {
    SHARE:SALES_SHARE+r'|渗透率|市场份额|市占率|份额',
    STOCK:r'保有量|在用数量',
    POINTS:r'充电|充换电|charging',
    IMPORTS:r'进口额|进口金额|进口总额',
    SALES:r'卖了|卖出|卖掉|销售量|销量|市场规模|市场容量|多少辆|年销量|sales volume|market size',
}
GAP = r'供需|缺口|供不应求|短缺|未满足|供给量|supply gap'
POLICY = r'税|关税|原产|认证|单证|申报|补贴|激励|登记|准入|合规|政策|法规|许可|协定|壁垒|报关|海关|vat|fta|tariff|rcep'
REGIONS = sorted(set(ISO.values()),key=len,reverse=True)


def intents(q):
    sample=PER_HUNDRED.search(q)
    normalized=q
    if sample:
        tail=q[sample.end():]
        count=SAMPLE_COUNT.match(tail)
        normalized=q[:sample.start()]+('新车占比'+tail[count.end():] if count else tail)
    volume_query = re.sub(SALES_SHARE, ' ', normalized)
    return [name for name,pattern in MATCH.items()
            if re.search(pattern, volume_query if name == SALES else normalized, re.I)]


def markets(q):
    text=q.replace('印尼','印度尼西亚')
    result=[]
    for country in REGIONS:
        if country in text and (country!='中国' or not re.search('中国[—与-]?东盟|从中国|中国出口|中国企业|中国生产|中国制造|中国的|中国向|中国车企|中国电动|中国纯电|中国新能源汽车',q)):
            result.append(country)
            text=text.replace(country,'')
    return sorted(result,key=lambda name:q.find('印尼' if name=='印度尼西亚' and '印尼' in q else name))


def context(body):
    q=prepare_question(body.question,GROUPS)['normalized_question']
    past=[m['content'] for m in conversation_context(body) if m['role']=='user']
    names=markets(q)
    used=False
    # Only carry explicit user intent and dates, never a previous assistant's figures.
    follow=bool(re.search('那|呢|同比|去年|前一年|上年|相比|继续|增速|增长|换成|对比|再看|前者|后者',q)
                or re.fullmatch(r'20\d\d年?[?？]?',q))
    # Explicit time expressions in this turn take precedence over previous years.
    relative=bool(re.search('去年|前一年|上年',q))
    if past and follow:
        topic=bool(intents(expanded(q)) or price_request(q) or topics_for(q) or re.search(GAP+'|'+POLICY,q,re.I))
        year=bool(re.search(YEAR+'|今年|明年|最新|近两年|近2年',q))
        for old in reversed(past):
            if not names and markets(old):
                names=markets(old)
                used=True
            if not topic and (intents(expanded(old)) or topics_for(old) or price_request(old) or re.search(GAP+'|'+POLICY+'|组装|出海|渠道|售后',old,re.I)):
                q=re.sub(YEAR,'',old)+' '+q
                used=topic=True
            if not year and (dates:=re.findall(YEAR,old)):
                inherited=[max(map(int,dates))-1] if relative else sorted(set(map(int,dates)))
                q+=' '+'、'.join(f'{y}年' for y in inherited)
                used=year=True
            if names and topic and year:break
    if not re.search(YEAR,q) and re.search('今年|去年|明年',q):
        q+=f" {date.today().year+int('明年' in q)-int('去年' in q)}年"
    return q,names or ([body.country.strip()] if body.country.strip() else []),used


def measurements(records):
    return [dict(obs,source_id=r['id'],role=metric_role(obs)) for r in records
            for obs in r.get('observations') or [] if valid_metric(obs)]


def annual_years(q):
    years={int(y) for y in re.findall(YEAR,q)}
    for start,end in re.findall(r'('+YEAR+r')\s*年?\s*(?:到|至|[-~—–])\s*('+YEAR+r')',q):
        a,b=sorted((int(start),int(end)))
        years.update(range(a,b+1))
    return sorted(years)


def unavailable_breakdown(q):
    if re.search(r'季度|[一二三四1234]季|q[1-4](?!\d)|[上下]半年|月度|\d+\s*月|[一二三四五六七八九十]+月|[本上下这]个?月|昨天|今天|上周|本周|周度|单日|月销量',q,re.I):
        return '目前只有全年统计，无法回答指定时段的数量。可改查同一国家的全年数据。'
    if re.search(r'省份|曼谷|雅加达|清迈|泗水|分省|各市',q):
        return '目前只有全国统计，无法回答该地区的数据。可改查所在国家的年度指标。'
    if re.search('|'.join(MODELS.values())+r'|哪.*车型|品牌|卖得最好|排行榜|比亚迪|特斯拉|车型排名|BYD|Tesla|AION|名爵|埃安',q,re.I):
        return '当前没有分品牌或车型的销量、份额和保有量统计。可查全国年度销量，或单独询问在售车型的公开价格。'
    if re.search(r'出口额|电池销量|商用车|摩托车',q):
        return '当前年度统计仅覆盖电动乘用车市场、充电接口及进口额，无法回答该细分问题。'
    return ''


def annual_answer(country,metrics,name,years,trend,*,per_hundred=False):
    data=series(metrics,name)
    if not data:return None,None,f'{country}没有可直接引用的年度{name}。'
    selected=years or [max(data)]
    if trend and len(selected)==1:selected=[selected[0]-1,selected[0]]
    lines=[];ids=[];values={};amounts=[]
    for y in selected:
        if y not in data:
            lines.append(f'{y} 年未收录')
        elif len(data[y])>1:
            lines.append(f'{y} 年来源数值不一致，暂不采用')
        else:
            v,sid=next(iter(data[y].items()))
            values[y]=v
            ids.append(sid)
            value=dict(year=y,amount=display(v,UNITS[name]))
            line=f"{y} 年 {value['amount']}"
            if per_hundred and name==SHARE:
                value['per_hundred']=f'每 100 辆新车中约有 {display(v,"辆")}电动乘用车'
                line+=f"（{value['per_hundred']}）"
            amounts.append(value)
            lines.append(line)
    title=f'{country}{name}'
    if not ids:return None,None,title+'，'+'，'.join(lines)+f'。库内最新记录年份为 {max(data)} 年。'
    if len(values)>=2:
        a,b=sorted(values)[-2:]
        if b==a+1:
            delta=values[b]-values[a]
            if name==SHARE:lines.append(f'{b} 年同比变化 {delta:+.2f} 个百分点')
            elif values[a]>0:lines.append(f'{b} 年同比 {delta/values[a]:+.1%}')
            else:lines.append('上年为零，无法计算同比增幅')
    item=dict(text=title+'，'+'，'.join(lines)+'。',source_ids=list(dict.fromkeys(ids)))
    if len(values)==len(selected):
        item['measurement']=dict(market=country,metric=name,values=amounts,
                                 change=lines[-1] if len(lines)>len(values) else '')
    return item,values,None


def policy_matches(q,records):
    terms=[w for w in ('关税','消费税','增值税','税率','原产','认证','登记','激励','补贴','申报','单证','试验','准入','海关','报关','估价','组装','本地生产','进口商','充电站','站点','经销','售后','消费者','渠道') if w in q]
    if re.search('vat',q,re.I):terms.append('增值税')
    if '关税' in terms:terms.extend(['进口税','税则','优惠税率','进口减免'])
    if '认证' in terms:terms+=['型式批准','技术证明','许可检验','车型试验']
    if '原产' in terms or re.search('acfta|form ?e',q,re.I):terms+=['原产地','Form E']
    if re.search('ev ?3[.]?5',q,re.I):terms.append('EV3.5')
    if '税费' in q:terms.extend(['关税','消费税','增值税'])
    if '组装' in q:terms+=['本地生产','本地制造','进口整车','整车进口']
    if re.search('政策|法规|合规|壁垒',q) and not terms:terms=['政策','登记','申报','税','准入']
    scored=[]
    for r in records:
        if r.get('research') and re.search(POLICY,q,re.I):continue
        title=r.get('title','')
        summary=r.get('summary','')
        score=sum(4 if t in title else 1 if t in summary else 0 for t in terms)
        if '关税' in q and ('增值税' in title or '消费税' in title) and '税费' not in q:continue
        if score and any(y in title for y in re.findall(YEAR,q)):score+=3
        if score and summary:scored.append((score,r))
    ranked=[r for _,r in sorted(scored,key=lambda x:-x[0])]
    selected=[]
    for pattern,facet in [('认证','型式批准|许可检验|车型试验'),('税','税|减免'),('组装','本地生产|组装'),('整车','进口整车|整车进口'),('登记','登记')]:
        if pattern in q:
            hit=next((r for r in ranked if re.search(facet,r.get('title',''))),None)
            if hit and hit not in selected:selected.append(hit)
    return (selected+[r for r in ranked if r not in selected])[:3]


def documents(q,records,country,mode):
    matches,trace=research(q,records,country,mode)
    blocked=any(t['stage']=='商品范围不符' for t in trace)
    if not trace or (not blocked and re.search('组装|EV3|激励',q,re.I)):
        extras=policy_matches(q,records)
        matches=list({r['id']:r for r in matches+extras}.values())[:max(3,len(matches))]
    return matches,trace


def tariff_codes(q):
    # Preserve national suffixes; never treat a shorter prefix as an exact match.
    if not re.search(r'HS|税号|税则|税目|税率|关税|海关编码|tariff',q,re.I):
        return set()
    return {re.sub(r'\D','',code) for code in
            re.findall(r'(?<!\d)\d{4}(?:[. ]?\d{2}){1,3}(?!\d)',q)}


def registration_text(data):
    rows=data['rows']
    period=rows[0]['period'] if len(rows)==1 else rows[0]['period']+' 至 '+rows[-1]['period']
    amount=f"{data['total']:,} 辆" if data['total'] is not None else '月份不完整，不计算合计'
    return f"泰国 {data['model']} {period} 新车登记量：{amount}。登记量不等于销量。"


def broad_metric_question(q):
    # Unrecognized place names, product categories or brands must not become global totals.
    words = (r'请问|帮我|请|看看|比较|对比|查询|分析|全球|世界|各国|所有|哪些|国家|市场|'
             r'最新|过去|最近|近|两|年|[0-9]+|至|到|电动乘用车|新能源汽车|电动车|乘用车|汽车|'
             r'趋势|增长|变化|同比|增速|如何|怎么样|是多少|多少|情况|排名|排行|最高|前|五|个|的|和|及|有|'
             r'[\s，。？、?~,–—-]+')
    return not re.sub(words, '', re.sub('|'.join(MATCH.values()), '', q, flags=re.I))


def open_market_answer(body, rows, q, prep, years):
    """Only compare exact annual figures. Never silently assign a destination."""
    evidence, answers = {}, []
    requested = intents(q)
    note = '尚未指定市场。先比较进口规模、销量趋势和供应来源，再按候选市场核对产品准入及渠道成本。可直接问“推荐 5 个欧洲市场”。'
    if re.search(POLICY, q, re.I):
        note = '不同市场的税则、认证和进口手续不同。先确认商品形态、原产地和进口月份，再在问题中写明目的地，例如“泰国纯电整车进口需要哪些认证？”'
    elif len(requested)==1 and len(years)<=2 and broad_metric_question(q):
        metric = requested[0]
        groups = defaultdict(list)
        for row in rows:
            if row['industry']==body.industry and (not row.get('applicableCountries') or row['country'] in row['applicableCountries']):
                groups[row['country']].append(row)
        by_market = {name:measurements(group) for name,group in groups.items()}
        stats = {name:series(values,metric) for name,values in by_market.items()}
        available = [y for values in stats.values() for y in values if len(values[y])==1]
        if available:
            year = max(years or available)
            period = years or [year]
            if len(period)==1 and re.search('趋势|增长|同比|近两年|变化',q):
                period = [year-1,year]
            eligible = [name for name,values in stats.items() if all(len(values.get(y,{}))==1 for y in period)]
            for name in sorted(eligible,key=lambda n:(-next(iter(stats[n][year])),n))[:5]:
                item,_,_=annual_answer(name,by_market[name],metric,period,False)
                answers.append(item)
                evidence.update({r['id']:r for r in groups[name] if r['id'] in item['source_ids']})
            note = (f'按 {year} 年{metric}降序展示 {len(eligible)} 个有可比数据的市场中的前 {len(answers)} 个，仅代表库内覆盖范围。'
                    if answers else '所选年份缺少同口径的年度记录，请换一个年份或在问题中写明具体市场。')
            if answers and metric==SALES:
                note += '销量包含纯电和插电混动车。'
    prep['semantic_status']='off'
    return dict(status='answered' if answers else 'needs_scope', markets=[], model_used=False,
                answer='\n'.join(a['text'] for a in answers) or note, direct_answers=answers,
                scope_note=note, evidence=list(evidence.values()), query_preprocessing=prep,
                unreviewed_source_ids=[i for i,r in evidence.items() if r.get('reviewStatus')!='已人工复核'],
                gaps=[], analogies=[], related=[], suggest_explore=False, unsupported_breakdown=False)


def quick_answer(body,rows):
    mode=mode_for(body)
    rows=admit(rows,mode)
    q,names,used=context(body)
    raw=q
    codes=tariff_codes(q)
    q=expanded(q)
    prep=prepare_question(q,GROUPS)
    steps=[]
    prep['retrieval_steps']=steps
    prep['expanded_terms']=q[len(raw):].strip().split()
    prep['used_history']=used
    years=annual_years(q)
    if not names:
        return open_market_answer(body,rows,raw,prep,years)
    snapshot=None if codes else registrations(raw,years,names,mode,body.industry)
    if snapshot and not re.search('销量|卖了|卖出|价格|售价|流程|材料|手续|政策|关税',raw):
        steps.append(dict(country='泰国',topic='新车登记量',stage='月度快照',source_id=None))
        prep['semantic_status']='off'
        return dict(registrations=snapshot,answer=registration_text(snapshot),status='answered' if snapshot['total'] is not None else 'no_evidence',
                    direct_answers=[],analogies=[],gaps=[],related=[],evidence=[],unreviewed_source_ids=[],
                    model_used=False,query_preprocessing=prep,markets=names,scope_note='',exact_code=False,
                    suggest_explore=False)
    entry=bool(re.search('出海|值得进入|进入市场|更适合|优先进入|优先考虑|哪个市场|投资机会|市场机会|如何布局|选哪个|哪国好',q))
    trend=bool(re.search('同比|与去年相比|和去年相比|比上年|比去年|趋势|增长|变化|增速|近两年|近2年|涨|降',q))
    needs_gap=bool(re.search(GAP,q,re.I))
    policy=bool(re.search(POLICY,q,re.I))
    requested=intents(q)
    if (getattr(body,'semantic',False) and len(names)==1 and not requested and not codes and not entry
            and not policy and not needs_gap and not topics_for(q) and not price_request(q)):
        from .semantic import suggests_sales_share
        # Market and year are resolved separately and can dominate short embeddings.
        topic=re.sub(YEAR+r'年?', '', raw.replace(names[0],'')).strip()
        if suggests_sales_share(topic):
            requested=[SHARE]
            prep['semantic_metric']=SHARE
    if entry and not policy and requested and not needs_gap and SALES not in requested:
        requested.append(SALES)
    if entry and not requested and not policy:
        requested=[SALES,SHARE]
        trend=True
    if not requested and (needs_gap or re.search('增长|趋势|增速|同比|市场有多大',q)):
        requested=[SALES]
    if re.search('市场规模|市场容量|市场有多大',q) and SHARE not in requested:requested.append(SHARE)
    scope_note=''
    if re.search('纯电|BEV|插混|PHEV',q,re.I) and any(n in requested for n in [SALES,SHARE,STOCK]):
        scope_note='未单独筛出指定动力类型。下列乘用车统计合并纯电和插混，仅供市场规模参考。'
    if needs_gap:scope_note='供需差额要用同口径的需求量减去可用供给量。下列销量仅供参考。'
    # A separate model-price question does not narrow national market statistics.
    clauses=re.split(r'[，,。?？;；、]|(?:和|以及)(?=(?:MG\s*4|AION|埃安|海豚|比亚迪).{0,10}(?:售价|标价|价格))',raw,flags=re.I)
    metric_scope=' '.join(c for c in clauses if not price_request(c) or intents(expanded(c)))
    original_metrics=requested.copy()
    missing_gap=False
    breakdown=unavailable_breakdown(metric_scope) if requested and not codes else ''
    if breakdown:
        requested=[]
        scope_note=''
        steps.append(dict(country='、'.join(names),topic='细分统计',stage='未匹配',source_id=None))
    if re.search('充电站数量|多少.*充电站|充电站有多少|多少座站',q) and '接口' not in q:
        requested=[name for name in requested if name!=POINTS]
    answers=[];notes=[breakdown] if breakdown else [];evidence={};comparison=defaultdict(list)
    matched_policy=False
    partial=False
    if len(names)>2 or len(years)>4:
        notes.append('请每次选择一到两个市场，最多指定四个年份。')
        names=[]
    for country in names:
        records=[r for r in rows if r['country']==country and r['industry']==body.industry
                 and (not r.get('applicableCountries') or country in r['applicableCountries'])]
        if codes:
            for code in sorted(codes):
                exact=[r for r in records if r.get('kind') in ('政策公告','业务指引')
                       and code in tariff_codes('HS '+r['title']+' '+str(r.get('summary','')))]
                steps.append(dict(country=country,topic='HS '+code,stage='精确匹配' if exact else '未匹配',
                                  source_id=exact[0]['id'] if exact else None))
                if not exact:
                    notes.append(f'{country}未找到明确列出 HS {code} 的准入或税则条目。请核对完整税号和进口日期。')
                for r in exact[:2]:
                    evidence[r['id']]=r
                    answers.append(dict(text=country+' · '+r['title']+'\n'+r['summary'],source_ids=[r['id']]))
            continue
        offers,missing_models=retail(q,country,mode)
        if price_request(q):
            if not offers or missing_models:
                steps.append(dict(country=country,topic='车型零售价',stage='未匹配',source_id=None))
                missing='、'.join(missing_models) or '对应车型'
                notes.append(f'{country}未找到{missing}可引用的零售价格。')
            if offers:
                notes.append('零售观察价有采集日期和配置差异，不能代替实际成交价、进口计税价格或经销商采购价。')
            for page in offers:
                evidence[page['id']]=page
                answers.append(dict(text=page['title']+'\n'+page['summary'],source_ids=[page['id']],
                                    retail=True))
                steps.append(dict(country=country,topic='车型零售价',stage='品牌价格资料',source_id=page['id']))
        metrics=measurements(records)
        evidence.update({r['id']:r for r in records})
        if needs_gap:
            pairs=comparable_gaps(metrics)
            if years:pairs=[g for g in pairs if g['period'] in map(str,years)]
            if not pairs:
                missing_gap=True
                notes.append(country+'缺少同产品、时期、地区和覆盖范围的需求量与可用供给量。销量只能说明已成交规模。可在市场分析的供需缺口中用订单与可交付数量试算。')
            for g in pairs[:3]:
                answers.append(dict(text=f"{country} {g['period']} {g['product']}（{g['geography']}，{g['coverage']}）需求 {g['demand']:,} − 可用供给 {g['supply']:,} = {g['difference']:,} {g['unit']}。",source_ids=g['source_ids']))
        period=years
        if trend and not years and len(names)==1:
            period=common_period(metrics,requested)
            if not period and len(requested)>1:
                notes.append('各指标没有共同的完整连续两年。请按各项实际年份查看，不宜直接比较变化。')
        for name in requested:
            item,values,note=annual_answer(country,metrics,name,period,trend,
                                          per_hundred=bool(PER_HUNDRED.search(raw)))
            steps.append(dict(country=country,topic=name,stage='年度统计' if item else '未匹配',
                              source_id=item['source_ids'][0] if item else None))
            if note:notes.append(note)
            if item:
                answers.append(item)
                comparison[name].append((country,values,item['source_ids']))
        if policy or topics_for(q) or not requested or re.search('消费者|站点',q):
            matches,trace=documents(q,records,country,mode)
            steps.extend(trace)
            missing=[s['topic'] for s in trace if not s['source_id']]
            if missing:
                partial=partial or any(t['stage']=='未匹配' for t in trace)
                notes.append(f"{country}在当前范围内未匹配到{'、'.join(missing)}的直接依据。")
            evidence.update({r['id']:r for r in matches})
            if not matches and not policy and not requested and re.search('调查|研究|偏好',q):
                matches=retrieve(q,country,body.industry,records)[0][:2]
            if matches:matched_policy=True
            for r in matches:
                summary=r.get('summary','')
                if not summary:continue
                linked=[s for s in trace if s['source_id']==r['id']]
                title=r['title'] if r['title'].startswith(country) else country+' · '+r['title']
                if r.get('period') and r['kind']=='市场数据':title+=' · '+str(r['period'])
                answers.append(dict(text=title+'\n'+summary,source_ids=[r['id']],
                                    topic='、'.join(s['topic'] for s in linked),
                                    via=next((s['via'] for s in linked if s.get('via')),None)))
            if policy or '组装' in q:
                if not matches:
                    if not missing:notes.append(f'{country}当前范围内无匹配的政策依据。请核对产品、计划进口月份和贸易方式。')
                else:
                    notes.append('以上为资料摘要。报价前请核对生效期、商品归类、原产资格及具体适用条件。')
                    if re.search('关税|免税|零税|原产|E证|Form E',q,re.I):scope_note='现有条目可用于核查优惠条件，不能据此确定本次进口的适用关税率。'
    # One bounded local supplement for a passenger-car entry decision.
    if (entry and len(names)==1 and not years and not codes and not policy
            and not price_request(q) and not breakdown and SALES in comparison
            and re.search('小型车|两厢车|乘用车|通勤车',q) and not re.search('商用|二手|电池出口',q)):
        seen={sid for item in answers for sid in item['source_ids']}
        offers,_=retail('在售车型',names[0],mode)
        for page in offers[:min(2,max(0,5-len(seen)))]:
            if page['id'] in seen or page['industry']!=body.industry:continue
            evidence[page['id']]=page
            answers.append(dict(text=page['title']+'\n'+page['summary'],source_ids=[page['id']],retail=True))
            steps.append(dict(country=names[0],topic='竞品价格',stage='市场机会补查',source_id=page['id']))
        if any(item.get('retail') for item in answers):
            notes.append('在售车型仅作价格带参考，标价和活动价不代表当前成交价。')
    for name,items in comparison.items():
        if len(items)!=2:continue
        (a,x,s),(b,y,t)=items
        common=x.keys() & y.keys()
        if not common:
            notes.append('两国可用年份不一致，暂不计算差值。')
            continue
        year=max(common)
        if years and year not in years:continue
        diff=x[year]-y[year]
        unit='个百分点' if name==SHARE else UNITS[name]
        conclusion=f'{a}与{b}相同' if not diff else f'{a if diff>0 else b}比{b if diff>0 else a}高 {display(round(abs(diff),5),unit)}'
        answers.insert(0,dict(text=f'{year} 年{name}，{conclusion}。',source_ids=s+t))
        if name==SALES and trend and year-1 in x and year-1 in y and x[year-1]>0 and y[year-1]>0:
            rates=[(x[year]/x[year-1]-1,a),(y[year]/y[year-1]-1,b)]
            (high,first),(low,second)=sorted(rates,reverse=True)
            if round(high,3)!=round(low,3):
                answers.insert(1,dict(text=f'{year} 年销量同比增速，{first}（{high:+.1%}）高于{second}（{low:+.1%}）。增速受上年基数影响。',source_ids=s+t))
    if entry and SALES in comparison:
        notes.append('初筛时，销量反映成交规模，新车占比反映电动化程度。下一步应在相同价格带对比目标车型的落地成本、当地竞品价格与售后覆盖，再决定进入顺序。')
    if not breakdown and not price_request(q) and re.search('车型|品牌|比亚迪|特斯拉',q) and not answers:
        notes.append('当前未收录可比较的分品牌、分车型销售排名。请区分经销商交付量与新车注册量，不能用全国销量代替。')
    if re.search('上牌|进口资质|进口商|提交|补交|迟交|申报|Form E|E证',q,re.I) and answers:
        notes.append('办理前核对进口方式、车辆用途及申报当日要求。关联资料只说明需要继续核对的环节。')
    if mode=='strict' and not answers:notes.insert(0,'没有可用的人工复核依据。本次未使用其他范围的资料。')
    if not answers and not notes:notes.append('没有找到能直接回答这个问题的资料。可按国家和年份查询电动乘用车销量、新车占比、公共充电接口或进口额。')
    if answers and any(n in comparison for n in (SALES,SHARE,STOCK)):
        notes.append('电动乘用车统计包含纯电和插混。不能直接用作纯电单一车型的销量。')
    if re.search('充电.*够|充电.*方便',q):
        notes.append('评估充电是否方便，还需要城市分布、快慢充类型、使用率与排队时间。全国总量不能说明到店或通勤路线上的可用性。')
    if POINTS in comparison:notes.append('公共充电接口数不等于站点数，也不能反映各地区覆盖率。')
    if IMPORTS in comparison:notes.append('进口额按全球伙伴合计，不代表从中国进口的金额或车辆数量。')
    if any(s['stage']=='协定资料补查' for s in steps):
        notes.append('协定资料按所列版本展示。请按商品范围和申报日复核，不能用历史条文确认本单资格。')
    prep['topics']=list(dict.fromkeys(prep['topics']+[s['topic'] for s in steps]))
    ids=list(dict.fromkeys(i for item in answers for i in item['source_ids']))
    from .semantic import supplement
    structured_only=bool(breakdown or codes or price_request(q) or (answers and comparison and
                        not policy and not topics_for(q) and not re.search('原因|建议|策略|如何进入|消费者|研究',q)))
    related,engine=([], 'off') if structured_only else supplement(body,raw,names,rows,ids)
    prep['semantic_status']='hybrid' if prep.get('semantic_metric') else engine
    guide=lookup_guide(q,names,codes=codes,missing_gap=missing_gap,breakdown=breakdown,
                       requested=original_metrics,policy=policy,answered=bool(ids),mode=mode)
    if snapshot:snapshot['summary']=registration_text(snapshot)
    return dict(registrations=snapshot,lookup_guide=guide,related=related,answer='\n'.join(a['text'] for a in answers),status='answered' if ids else 'no_evidence',
        direct_answers=answers,analogies=[],gaps=list(dict.fromkeys(notes)),evidence=[evidence[i] for i in ids],
        unreviewed_source_ids=[i for i in ids if evidence[i].get('reviewStatus')!='已人工复核'],
        model_used=False,query_preprocessing=prep,markets=names,scope_note=scope_note if answers else '',
        unsupported_breakdown=bool(breakdown),exact_code=bool(codes),suggest_explore=mode=='standard' and (partial or ((policy or '组装' in q) and not matched_policy)))


def focus_evidence(body,rows,ranked):
    q,_,_=context(body)
    q=expanded(q)
    mode=mode_for(body)
    pool=[r for r in rows if r['country']==body.country and r['industry']==body.industry
          and (not r.get('applicableCountries') or body.country in r['applicableCountries'])]
    priority,trace=documents(q,pool,body.country,mode)
    offers,_=retail(q,body.country,mode)
    priority+=offers
    priority=list({r['id']:r for r in priority}.values())
    if price_request(q) and not trace and not intents(q):return offers[:5]
    legal=re.search(POLICY,q,re.I)
    if legal and not intents(q) and not re.search('市场规模|趋势|消费者|充电',q):
        return priority[:5] if trace else (priority or [r for r in ranked if r.get('kind') in ('政策公告','业务指引')])[:5]
    requested=intents(q)
    if not requested and not legal and re.search('出海|值得进入|更适合|市场机会|布局|趋势|供需',q):
        requested=[SALES,SHARE]
    for name in requested:
        data=series(measurements(pool),name)
        for year in sorted(data,reverse=True):
            if re.search(YEAR,q) and str(year) not in q:continue
            if len(data[year])==1:
                sid=next(iter(data[year].values()))
                priority.append(next(r for r in pool if r['id']==sid))
                break
    if trace and not requested:return priority[:5]
    if requested:
        # Reserve room for numeric evidence before optional linked documents.
        follow_ids={s['source_id'] for s in trace if s.get('via')}
        priority.sort(key=lambda r:r['id'] in follow_ids)
        # Never pad a focused numeric request with unrelated snapshots or old series.
        ranked=[r for r in ranked if not r.get('observations') and
                re.search('消费者|渠道|售后|调查|政策|法规|组装|认证',q)]
    return list({r['id']:r for r in priority+ranked}.values())[:5]


def assist(body,rows):
    from fastapi import HTTPException
    from .qa_service import answer_question
    quick=quick_answer(body,rows)
    if body.strategy=='lookup' or not quick['markets']:return quick
    if quick.get('registrations'):
        quick['notice']='登记数据来自本地月表，未调用模型。'
        return quick
    if quick['unsupported_breakdown']:
        quick['notice']='缺少对应统计口径，未调用模型。'
        return quick
    query=context(body)[0]
    if tariff_codes(query):
        quick['notice']='指定税号只展示精确匹配的资料，未调用模型。'
        return quick
    if not quick['evidence'] and quick['query_preprocessing']['retrieval_steps']:
        quick['notice']='没有匹配的直接依据，未调用模型。'
        return quick
    if len(quick['evidence'])>5:
        quick['notice']='本题匹配超过 5 份资料。已保留完整直查结果，请按主题拆分问题后再进行模型研判。'
        return quick
    if len(quick['markets'])==1 and quick['markets']!=[body.country]:
        body=body.model_copy(update={'country':quick['markets'][0]})
    if quick['markets']!=[body.country]:
        quick['notice']='已按问题中的市场直查。跨市场对比使用资料直查，可选择单一市场继续研判。'
        return quick
    from .qa_planner import expand
    plan=expand(body,rows,quick,quick_answer)
    if plan:
        quick['query_preprocessing']['plan']=plan
        quick['model_attempted']=True
    try:
        steps=quick['query_preprocessing']['retrieval_steps']
        supplemental=[]
        if (quick['related'] and len(quick['evidence'])<5
                and not any(a.get('measurement') or a.get('retail') for a in quick['direct_answers'])):
            supplemental=list(supporting_documents(query,quick['related'],steps))[:5-len(quick['evidence'])]
        bundle=EvidenceBundle.from_lookup(quick,body,supplemental)
        annual=list(bundle.annual)
        result=answer_question(body,rows,require_target_evidence=True,bundle=bundle)
        if not result.get('direct_answers') and quick['direct_answers']:
            quick['model_attempted']=True
            quick['notice']='模型未提供可引用的直接回答，保留资料直查结果。'
            return quick
        if plan:
            usage=result.get('model_usage',{})
            result['model_usage']={k:usage.get(k,0)+plan['usage'].get(k,0) for k in usage.keys()|plan['usage'].keys()}
        result['markets']=quick['markets']
        if any(item.get('retail') for item in quick['direct_answers']):
            result['direct_answers'].extend(item for item in quick['direct_answers'] if item.get('retail'))
            result['gaps']=list(dict.fromkeys(result['gaps']+[g for g in quick['gaps'] if '成交价' in g]))
        cited={r['id'] for r in result['evidence']}
        result['related']=[r for r in quick['related'] if r['id'] not in cited]
        result['lookup_guide']=quick['lookup_guide']
        if bundle.missing or any('共同的完整连续两年' in g for g in quick['gaps']):
            result['gaps']=list(dict.fromkeys(result['gaps']+quick['gaps']))
        result['scope_note']=quick['scope_note']
        if annual:
            result['annual_metrics']=annual
        if bundle.records:
            result['evidence']=quick['evidence']+[r for r in supplemental if r['id'] in cited]
            result['unreviewed_source_ids']=[r['id'] for r in result['evidence'] if r.get('reviewStatus')!='已人工复核']
            for row in supplemental:
                if row['id'] in cited:
                    steps.append(dict(country=body.country,topic=row['title'],stage='语义补查',source_id=row['id']))
        result['query_preprocessing']=quick['query_preprocessing']
        return result
    except HTTPException as exc:
        code=exc.detail.get('code') if isinstance(exc.detail,dict) else None
        if code in ('NO_STANDARD_EVIDENCE','NO_REVIEWED_EVIDENCE','NO_SCAN_EVIDENCE'):
            quick['notice']='当前范围没有足够的目标国依据，未调用模型。'
        elif code=='MODEL_NOT_CONFIGURED':
            quick['notice']='未配置模型，已使用资料直查。'
        elif exc.status_code in (502,503,504):
            quick['notice']='模型请求未成功或回答未通过校验，已回退到资料直查。'
            quick['model_attempted']=True
        else:raise
        return quick
