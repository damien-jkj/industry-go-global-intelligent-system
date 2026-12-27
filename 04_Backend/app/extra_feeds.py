import csv
import json
from datetime import date
from pathlib import Path
from .markets import MARKETS

DATA=Path(__file__).resolve().parents[1]/'data'
TRADE='https://comtradeapi.un.org/public/v1/preview/C/A/HS?period={year}&cmdCode=870380&flowCode=M&partnerCode=0&partner2Code=0&customsCode=C00&motCode=0'
IEA='https://www.iea.org/data-and-statistics/data-product/global-ev-outlook-2026'
CODES=dict(zip(map(int,'764 360 704 458 702 608 116 418 156 392 410 699 524 276 826 251 579 752 724 381 40 56 100 757 196 203 208 233 246 300 191 348 372 352 440 442 428 528 616 620 642 643 703 705 842 124 484 76 152 170 188 784 376 400 792 860 36 554 710 690'.split()),
    'THA IDN VNM MYS SGP PHL KHM LAO CHN JPN KOR IND NPL DEU GBR FRA NOR SWE ESP ITA AUT BEL BGR CHE CYP CZE DNK EST FIN GRC HRV HUN IRL ISL LTU LUX LVA NLD POL PRT ROU RUS SVK SVN USA CAN MEX BRA CHL COL CRI ARE ISR JOR TUR UZB AUS NZL ZAF SYC'.split(),strict=True))
CODES.update({356:'IND',250:'FRA',380:'ITA',756:'CHE',840:'USA'})


def trade(*, year=None):
    values={}
    for path in sorted((DATA/'comtrade').glob('*.json')):
        if year is not None and path.stem != year:
            continue
        for r in json.loads(path.read_text('utf8')):
            code=CODES.get(r['reporterCode'])
            v=r['primaryValue']
            if not code or code not in MARKETS or v is None:
                continue
            if (str(r['period'])!=path.stem or str(r['cmdCode'])!='870380' or r['flowCode']!='M'
                or r['partnerCode']!=0 or r['partner2Code']!=0 or r['customsCode']!='C00'
                or str(r['motCode'])!='0' or not 0<=v<1e15):
                raise ValueError('invalid trade record')
            key=code,path.stem
            if key in values and values[key]!=v:
                raise ValueError('conflicting trade records')
            values[key]=v
    return values


def charging():
    names={v['en']:k for k,v in MARKETS.items()}
    names.update({'Korea':'KOR','Viet Nam':'VNM','Türkiye':'TUR','United States':'USA','United Kingdom':'GBR'})
    groups={}
    with (DATA/'iea_ev.csv').open(encoding='utf-8-sig',newline='') as f:
        for raw in csv.DictReader(f):
            r={k.strip().lower():v.strip() for k,v in raw.items()}
            code=names.get(r['region'])
            if not code or r['category']!='Historical' or r['parameter']!='EV charging points':
                continue
            if r['unit']!='charging points' or not 2010<=int(r['year'])<date.today().year:
                continue
            kind=r['powertrain'].lower()
            if kind not in ('publicly available fast','publicly available slow','publicly available total'):
                continue
            val=float(r['value'])
            g=groups.setdefault((code,r['year']),{})
            if not 0<=val<1e9 or kind in g:
                raise ValueError('invalid charging series')
            g[kind]=val
    out={}
    for key,g in groups.items():
        total=g.get('publicly available total')
        if total is not None and len(g)==3 and abs(sum(g.values())-2*total)>1:
            raise ValueError('charging total disagrees with components')
        if total is None and len(g)==2:
            total=sum(g.values())
        if total is not None:
            out[key]=round(total)
    return out
