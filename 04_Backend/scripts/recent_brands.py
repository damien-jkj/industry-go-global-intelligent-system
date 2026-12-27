"""Run from repository root. Requires openpyxl and pdftotext -layout output for LTA M03."""
import json,re,sys
from collections import Counter,defaultdict
from pathlib import Path
import openpyxl

sg_url='https://www.lta.gov.sg/content/dam/ltagov/who_we_are/statistics_and_publications/statistics/pdf/M03-Car_Regn_by_make.pdf'
ca_url='https://www.energy.ca.gov/filebrowser/download/10036?fid=10036'
def export(rows):
    return [[a,b,n] for (a,b),n in rows.most_common() if n>0]

def singapore(path):
    text=Path(path).read_text(encoding='utf8')
    if '2026-11' not in text or '2026-12' in text:raise ValueError('Check M03 reporting period')
    bev=Counter()
    total=0
    for line in text.splitlines():
        m=re.match(r'^\s*(.+?)\s+(?:PI|AMD)\s+(.+?)\s+(\d+)\s+',line)
        if not m:continue
        brand,fuel,n=m.groups()
        total+=int(n)
        if fuel.strip()=='Electric':
            bev[brand.strip().replace('B.M.W.','BMW'),'']+=int(n)
    if total!=22573+27144:raise ValueError(total)
    return dict(name='新加坡',source='LTA · M03',url=sg_url,period='2026 年 1–11 月',unit='注册量',
                note='新注册汽车，不含出租车。合并授权经销商与平行进口，仅统计 Electric。原表未披露具体车型。',rows=export(bev),total=total)

def california(path):
    book=openpyxl.load_workbook(open(path,'rb'),read_only=True,data_only=True)
    if 'Sept 30, 2026' not in str(book['Readme']['A3'].value):raise ValueError('Check CEC reporting period')
    bev=Counter()
    quarters=Counter()
    for year,q,county,fuel,make,model,n in book['County'].iter_rows(min_row=2,values_only=True):
        if year==2026 and fuel=='Electric':
            quarters[q]+=n
            bev[make or '未标明',model or '未标明']+=n
    if set(quarters)!={1,2,3}:raise ValueError(quarters)
    print(quarters)
    return dict(name='美国加州',source='CEC · New ZEV Sales',url=ca_url,period='2026 年 1–9 月',unit='销量',
                note='仅覆盖加州。按县汇总轻型车纯电新车销量，含非乘用车型。由 DMV 登记记录推算，季度初值可能修订。',rows=export(bev))

data={'SGP':singapore(sys.argv[1]),'US-CA':california(sys.argv[2])}
for k,d in data.items():print(k,len(d['rows']),sum(row[2] for row in d['rows']),d['rows'][:2])
Path('05_Frontend/src/recentBrands.json').write_text(json.dumps(data,ensure_ascii=False),encoding='utf8')
