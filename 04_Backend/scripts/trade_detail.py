"""Build validated Comtrade detail for the research workspace."""
from global_imports import geography,cache,root,TRADE,read
import sys,json,time,httpx,math
from collections import Counter

folder=cache/'trade'
target=root/'data/trade_detail.json'
reporters=[826,276,764,842,251,76,36,458,579,56,792,724,757,381,124,528,410,392,484,360]

def jobs():
    for month in range(1,12):
        period=f'2026{month:02}'
        yield 'extra'+period,TRADE.replace('/C/A/','/C/M/').format(year=period)
    for num in [616,703,32,398,752,40,208,620,203,372,554,702,682,784,710,344]:
        yield 'extra'+str(num),TRADE.format(year=2025).replace('partnerCode=0','reporterCode='+str(num))
    for year in (2025,2024,2023):
        for m in range(1,13):
            period=str(year*100+m)
            yield 'month_'+period,TRADE.replace('/C/A/','/C/M/').format(year=period)
    for num in reporters:
        yield 'partners2025_'+str(num),TRADE.format(year=2025).replace('partnerCode=0','reporterCode='+str(num))

def fetch():
    folder.mkdir(exist_ok=True,parents=True)
    for name,url in jobs():
        file=folder/(name+'.json')
        if file.exists():continue
        r=httpx.get(url,timeout=35)
        r.raise_for_status()
        rows=r.json()['data']
        if not rows and name.startswith('extra2026'):
            time.sleep(13)
            continue
        if not 0<len(rows)<500:raise ValueError(name)
        file.write_text(json.dumps(rows),encoding='utf8')
        time.sleep(12)

def build():
    codes,markets,_=geography()
    catalog=read(root.parent/'05_Frontend/src/tradeSnapshot.json')['markets']
    result={}
    files=[folder/(name+'.json') for name,_ in jobs()]
    for year in range(2017,2026):
        files.extend(folder/(tag+str(year)+'.json') for tag in ['all','cn'])
    for f in files:
        if not f.exists():continue
        rows=read(f)
        if not 0<len(rows)<500:raise ValueError(f)
        for r in rows:
            code=codes.get(r['reporterCode'])
            if code not in catalog:continue
            period=r['period']
            partner=r['partnerCode']
            amount=r['primaryValue']
            if (r['cmdCode'],r['flowCode'],r['partner2Code'],r['customsCode'],r['motCode'])!=('870380','M',0,'C00',0) or not math.isfinite(amount) or amount<0:raise ValueError(f)
            if f.stem.startswith(('month_','extra2026')):
                if period!=f.stem[-6:] or partner!=0 or r['freqCode']!='M':raise ValueError(f)
            elif f.stem.startswith(('partners','extra')):
                if period!='2025' or r['freqCode']!='A' or code!=codes[int(f.stem.replace('extra','').split('_')[-1])]:raise ValueError(f)
                if partner in (0,156):continue
            elif f.stem!=({0:'all',156:'cn'}[partner]+period):raise ValueError(f)
            if len(period)==4 and partner in (0,156) and catalog[code][4][period][int(partner==156)]!=amount:raise ValueError('Rebuild global_imports first')
            q=r.get('qty')
            flag='missing'
            if r.get('qtyUnitCode')==5 and q and q>0:
                flag='valid' if r.get('isQtyEstimated') is False and float(q).is_integer() else 'estimated'
            key=(code,period,partner)
            if key in result:raise ValueError(key)
            result[key]=[round(amount,3),int(q) if flag=='valid' else None,flag]
    names={str(k):markets[v][0] for k,v in codes.items() if v in markets}
    names.update({'0':'全球','156':'中国','97':'欧盟','899':'未列明地区'})
    payload=dict(names=names,rows=[[*k,*v] for k,v in sorted(result.items())])
    print(len(result),Counter(r[5] for r in payload['rows']),len({p for c,p,k in result if len(p)==6}))
    if target.exists() and len(read(target)['rows'])>len(result):raise ValueError('Refusing smaller snapshot')
    tmp=target.with_suffix('.tmp')
    tmp.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    tmp.replace(target)

if __name__=='__main__':
    if '--fetch' in sys.argv:fetch()
    build()
