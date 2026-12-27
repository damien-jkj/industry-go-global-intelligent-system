"""Annual EV evidence, robust checks and entropy-weighted TOPSIS."""
from .trust_score import score as trust_score
from collections import defaultdict
from statistics import median
from math import log, sqrt, dist
from datetime import date

FIELDS = [('电动乘用车销量','辆','electric car sales'),('电动车占新车销量','%','electric car market share'),
          ('公共充电接口数量','个','public charging points'),('纯电乘用车新注册量','辆','BEV registrations'),
          ('电动乘用车保有量','辆','electric car stock'),('电动车占在用汽车比例','%','electric car fleet share'),('纯电动乘用车进口额','美元','HS 870380 imports USD')]


def origin_key(name):
    import re
    key=' '.join((name or '').casefold().split())
    if re.search(r'\b(iea|owid)\b|国际能源署|international energy agency|our world in data',key):
        return 'IEA / OWID'
    if re.search(r'\bjpj\b|马来西亚陆路交通局|jabatan pengangkutan jalan',key):
        return 'JPJ'
    return key


def reconcile(items):
    # Collapse repeated reports from the same origin. Do not count mirrors as votes.
    origins = defaultdict(list)
    for item in items:
        origins[origin_key(item['origin'])].append(item['value'])
    values = []
    exact_conflict = False
    for origin, group in origins.items():
        precise = [i['value'] for i in items if origin_key(i['origin'])==origin and not i['qualifier']]
        exact_conflict |= len(set(precise)) > 1
        values.append(median(precise or group))
    center = median(values)
    mad = median(abs(x-center) for x in values)
    conflict = exact_conflict or any(max(v)-min(v)>max(v)*.05 for v in origins.values())
    conflict |= max(values)-min(values)>max(values)*.05
    outliers = [i['id'] for i in items if len(values)>=3 and
                abs(i['value']-center)>max(3*1.4826*mad,abs(center)*.05)]
    spread=(max(values)-min(values))/max(values) if max(values) else 0
    coverage={str(i.get('coverage') or '').strip() for i in items}
    precise={origin_key(i['origin']) for i in items if not i['qualifier']}
    precise-= {'','未知','不详','unknown','未提供'}
    if len(coverage)>1:
        conflict=True
        verdict='统计范围不同'
    elif conflict:
        verdict='来源间数值冲突' if spread>.05 else '同源记录冲突'
    elif len(origins)<2:
        verdict='单一来源' if len(items)==1 else '同源重复'
    elif len(precise)<2 or '' in coverage:
        verdict='多源接近，口径或精度待核'
    else:
        verdict='多源一致'
    return dict(verdict=verdict,spread=round(spread*100,3) if len(values)>1 and len(coverage)==1 else None,
                value=None if conflict else center, conflict=conflict, count=len(values),
                outliers=outliers, items=items)


def rank(matrix, preference, *, equal=False):
    if len(matrix)<2:
        return [], []
    columns=list(zip(*matrix.values()))
    normalized=[]
    info=[]
    for col in columns:
        span=max(col)-min(col)
        v=[(x-min(col))/span if span else 0 for x in col]
        normalized.append(v)
        p=[x/sum(v) for x in v if x]
        info.append(max(0,1+sum(x*log(x) for x in p)/log(len(col))) if p else 0)
    weights=[float(a>0) if equal else a*b for a,b in zip(info,preference)]
    if not sum(weights):
        return [], []
    weights=[x/sum(weights) for x in weights]
    result=[]
    for country,row in zip(matrix,zip(*normalized)):
        point=[x*w for x,w in zip(row,weights)]
        low=dist(point,[0]*len(weights))
        high=dist(point,weights)
        result.append(dict(country=country,score=round(100*low/(low+high),2),raw=matrix[country]))
    return sorted(result,key=lambda x:-x['score']),weights


def sensitivity(matrix):
    # Compare all slider positions, including ties at displayed precision.
    ranges=[]
    for scale in range(0,101,5):
        ranking,_=rank(matrix,[scale,100-scale])
        if not ranking:
            continue
        leaders=[r['country'] for r in ranking if r['score']==ranking[0]['score']]
        if ranges and ranges[-1]['leaders']==leaders:
            ranges[-1]['end']=scale
        else:
            ranges.append(dict(start=scale,end=scale,leaders=leaders))
    return ranges


def research(rows,countries,year,preference):
    audits={}
    groups=defaultdict(list)
    from .decision_service import valid_metric
    for r in rows:
        if r.get('country') not in countries or r.get('industry')!='新能源汽车':
            continue
        for m in r.get('observations',[]):
            if not valid_metric(m) or m['basis']!='统计值' or not m['period'].isdigit() or len(m['period'])!=4:
                continue
            for k,(name,unit,_) in enumerate(FIELDS):
                if m['metric']!=name or m.get('qualifier') in ('超过','不足','至少','大于','小于'):
                    continue
                value=m['value']
                if unit=='辆' and m['unit']=='万辆':
                    value*=10000
                elif unit!=m['unit']:
                    continue
                if unit=='%' and value>100:
                    continue
                key=(r['country'],int(m['period']),k)
                audit=r.get('crossCheck') or {}
                if audit.get('accepted') and r['id'].startswith('STAT-'):
                    audits[r['id']]=audit['reviews']
                groups[key].append(dict(id=r['id'],origin=r.get('originalPublisher') or r['publisher'],
                    linked=str(r.get('url','')).startswith(('https://','http://')),value=value,qualifier=m.get('qualifier',''),coverage=m.get('coverage',''),status=r.get('reviewStatus')))
    cells={}
    for key,items in groups.items():
        cell=reconcile(items)
        for item in items:
            reviews=audits.get(item['id'],[])
            if len(reviews)==2 and all(type(r.get(k)) is int for r in reviews for k in ('relevance','fidelity')):
                # Fixed first-party JPJ or attributed OWID feed, full-year CSV.
                item['trust']=trust_score('market',100 if key[2]==3 else 90,
                    [r['relevance'] for r in reviews],key[1],100 if item['coverage'] else 80,
                    [r['fidelity'] for r in reviews],
                    cell['spread'] if cell['verdict'] in ('多源一致','来源间数值冲突') else None,
                    ['来源冲突'] if cell['conflict'] else [])
        # Availability and cross-source agreement are separate.
        for item in items:
            official=origin_key(item['origin']) in ('IEA / OWID','JPJ','un comtrade')
            item['qualityPoints']=dict(source=25 if official else 0,
                agreement=25 if cell['verdict']=='多源一致' else 0,
                completeness=15 if item['coverage'] else 10,
                freshness=round(15*0.82**max(0,date.today().year-key[1])) if key[1]<=date.today().year else 0,
                validity=0 if cell['conflict'] else 10,
                traceability=10 if item.get('linked') else 0)
            item['quality']=sum(item['qualityPoints'].values())
        cells[key]=cell
    plan=[]
    matrix={}
    markets=[]
    for c in countries:
        history=[[] for _ in FIELDS]
        for (country,y,k),cell in sorted(cells.items()):
            if country==c and y<=year:
                history[k].append(dict(year=y,**cell))
        series=history[0]
        row=[cells.get((c,year,k)) for k in range(len(FIELDS))]
        for k,cell in enumerate(row):
            if cell and cell['verdict']=='多源一致':
                continue
            last=max((y for country,y,j in cells if country==c and j==k and y<year),default=None)
            priority=100 if cell and cell['conflict'] else 30 if cell else 65+min(25,5*(year-last)) if last else 95
            plan.append(dict(country=c,field=k,priority=priority,reason='口径或数值冲突' if priority==100 else cell['verdict'] if cell else '缺少年度值',last=last))
        prev=cells.get((c,year-1,0))
        growth=None
        if prev and prev['value'] and row[0] and row[0]['value'] is not None and prev['items'][0]['coverage']==row[0]['items'][0]['coverage']:
            growth=round(100*(row[0]['value']/prev['value']-1),2)
            matrix[c]=[row[0]['value'],growth]
        markets.append(dict(country=c,cells=row,series=series,history=history,growth=growth))
    ranking,weights=rank(matrix,preference)
    return dict(gapSync=True,year=year,markets=markets,fields=FIELDS,ranking=ranking,weights=weights,sensitivity=sensitivity(matrix),
                plan=sorted(plan,key=lambda p:-p['priority']),years=sorted({date.today().year-1,year,*(y for _,y,_ in cells)},reverse=True))
