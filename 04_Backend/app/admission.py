"""Read-time eligibility. Never promote a source's stored review status."""
from collections import defaultdict
from datetime import date
from math import isfinite
from typing import Literal

from .markets import ISO
from .snapshot_evidence import projections
from .market_agent import FIELDS

Mode = Literal['standard', 'strict', 'explore']
SLUGS = {0:'electric-car-sales', 1:'electric-car-sales-share',
         4:'electric-car-stocks', 5:'share-car-stocks-electric'}
CODES = {name: code for code, name in ISO.items()}


def mode_for(body):
    # Old clients used a boolean. An explicit human-only request always wins.
    if not getattr(body, 'include_pending', True):
        return 'strict'
    return getattr(body, 'review_mode', None) or 'explore'


def series(row):
    code = CODES.get(row.get('country'))
    if (not code or row.get('industry') != '新能源汽车' or row.get('kind') != '市场数据'
            or row.get('publisher') != 'Our World in Data'
            or row.get('originalPublisher') != '国际能源署 IEA'):
        return None
    for i, slug in SLUGS.items():
        if row.get('url') == f'https://ourworldindata.org/grapher/{slug}?tab=table&country={code}':
            return code, i


# Only the known full-population feed descriptions are eligible for automatic use.
SCOPES = {
    0:'IEA 电动乘用车合计，含纯电和插混。年度销量不等同于注册量或进口量。',
    1:'纯电与插电混动乘用车。当年新车销量中的电动汽车比例。',
    4:'纯电与插电混动乘用车。在用电动汽车总数。',
    5:'纯电与插电混动乘用车。在用汽车中电动汽车的比例。',
}


def checked(row, key, totals):
    if row.get('scope') not in (None, '', SCOPES[key[1]], '纯电及插电混动乘用车，年度统计'):
        return {}
    metric, unit, _ = FIELDS[key[1]]
    values = {}
    valid = True
    for item in row.get('observations') or []:
        if not isinstance(item, dict):
            valid = False
            continue
        year, value = item.get('period'), item.get('value')
        if (not isinstance(year, str) or not year.isascii() or not year.isdecimal()
                or len(year) != 4 or not 2000 <= int(year) < date.today().year
                or item.get('coverage') or item.get('metric') != metric or item.get('unit') != unit
                or item.get('basis') != '统计值' or item.get('qualifier')
                or type(value) not in (int, float) or not 0 <= value <= 10**10
                or not isfinite(value) or (value > 100 if unit == '%' else int(value) != value)):
            valid = False
            continue
        # Preserve evidence of a conflict even when another year disqualifies this row.
        totals[key, year].add(value)
        if year in values:
            valid = False
        values[year] = value
    return values if valid else {}


def admit(rows, mode):
    if mode == 'explore':
        return rows
    totals = defaultdict(set)
    snapshots = projections(rows) if mode == "standard" else {}
    candidates = {}
    if mode == 'standard':
        for r in rows:
            key = series(r)
            if key and (values := checked(r, key, totals)):
                candidates[r['id']] = key, values

    result = []
    for r in rows:
        status = r.get('reviewStatus')
        if status == '已人工复核':
            result.append(dict(r, admission='human'))
        elif mode == 'standard' and status == 'AI审核通过' and r.get('kind') == '学术研究与行业调查' and r.get('aiReview') and r.get('aiReviewedAt'):
            result.append(dict(r, admission='ai'))
        elif status == '待人工复核' and r['id'] in snapshots:
            result.append(snapshots[r['id']])
        elif status == '待人工复核' and r['id'] in candidates and r.get('version', 1) == 1:
            key, values = candidates[r['id']]
            if any(len(totals[key, year]) != 1 for year in values):
                continue
            metric, unit, _ = FIELDS[key[1]]
            obs = [dict(metric=metric, unit=unit, basis='统计值', period=y, value=v)
                   for y, v in sorted(values.items())]
            # Only admit the structured measurements, never unchecked narrative.
            record = {k:r[k] for k in ('id','version','country','industry','kind','publisher',
                      'originalPublisher','url','curation','reviewStatus','accessedAt') if k in r}
            record.update(admission='rule', observations=obs, title=r['country']+metric,
                          scope=SCOPES[key[1]], period='、'.join(sorted(values)),
                          published='动态统计表', summary=metric+'，'+'、'.join(
                              f'{y} 年 {v}{unit}' for y,v in sorted(values.items())))
            result.append(record)
    return result
