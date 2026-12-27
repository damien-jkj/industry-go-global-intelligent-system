"""Allow only checked annual observations from the two reviewed file versions."""
import csv
import hashlib

from . import extra_feeds as feeds
from .market_agent import FIELDS
from .markets import ISO

YEAR = '2025'
MARKETS = ('THA', 'IDN')
FILES = {
    2: ('iea_ev.csv', 'cd43e43f152bbd10c5cdf75bf2bc6493f76cceb42a28b7266c4bac53512d4e14'),
    6: ('comtrade/2025.json', 'e8cf474ec050f9480dcd7ce7e182ac4fd35a843fe88880c5ede2f0fc3fe83644'),
}
SCOPES = {
    2: '公共充电点，快慢充合计，不等于充电站数量',
    6: 'HS 870380，全球伙伴进口金额（当年美元），不等于销量',
}


def measurements(field):
    name, digest = FILES[field]
    path = feeds.DATA / name
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f'{name} 已变化，需要重新核对原表')
    values = feeds.charging() if field == 2 else feeds.trade(year=YEAR)
    return {(code, YEAR): values[code, YEAR] for code in MARKETS}


def projections(rows):
    """Return fresh records without carrying over narrative or approval flags."""
    result = {}
    for field in FILES:
        ids = {f'STAT-{code}-{field}-{YEAR}-{YEAR}': code for code in MARKETS}
        candidates = [r for r in rows if r.get('id') in ids]
        if not candidates:
            continue
        try:
            values = measurements(field)
        except (OSError, ValueError, KeyError, TypeError, csv.Error):
            continue
        metric, unit, _ = FIELDS[field]
        owner = '国际能源署 IEA' if field == 2 else 'UN Comtrade'
        url = feeds.IEA if field == 2 else feeds.TRADE.format(year=YEAR)
        for r in candidates:
            code = ids[r['id']]
            country = ISO[code]
            value = values[code, YEAR]
            obs = dict(metric=metric, unit=unit, period=YEAR, basis='统计值',
                       coverage=SCOPES[field], sourceUrl=url, value=value)
            expected = dict(country=country, industry='新能源汽车', kind='市场数据',
                            publisher=owner, originalPublisher=owner, period=YEAR, url=url,
                            scope=SCOPES[field], curation='rule', reviewStatus='待人工复核',
                            version=1, observations=[obs])
            if any(r.get(k) != v for k, v in expected.items()):
                continue
            if any(m.get('value') != value for other in rows
                   if other.get('country') == country and other.get('industry') == '新能源汽车'
                   for m in other.get('observations') or [] if isinstance(m, dict)
                   and m.get('metric') == metric and m.get('period') == YEAR
                   and m.get('unit') == unit and m.get('basis') == '统计值'
                   and not m.get('qualifier')):
                continue
            result[r['id']] = dict(expected, id=r['id'], admission='rule',
                                   title=country+metric, published='年度统计快照',
                                   summary=f'{YEAR} 年{country}{metric} {value}{unit}。{SCOPES[field]}')
    return result
