"""Refresh HS 870380 annual demand. Run from 04_Backend, optionally with --refresh."""
import json, sys, time, math
from pathlib import Path
import httpx
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from app.extra_feeds import CODES, MARKETS, TRADE
cache=root/'data/private'
out=root.parent/'05_Frontend/src/tradeSnapshot.json'
geo='https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ne_110m_admin_0_countries.geojson'
years=range(2017,2026)
continents={'North America':'北美洲','South America':'南美洲','Asia':'亚洲','Europe':'欧洲','Africa':'非洲','Oceania':'大洋洲'}

def read(p):
    return json.loads(p.read_text(encoding='utf8'))

def download():
    (cache/'trade').mkdir(exist_ok=True,parents=True)
    with httpx.Client(timeout=60,follow_redirects=True) as client:
        (cache/'countries.geojson').write_bytes(client.get(geo).raise_for_status().content)
        for y in years:
            for tag,partner in [('all',0),('cn',156)]:
                url=TRADE.format(year=y).replace('partnerCode=0',f'partnerCode={partner}')
                records=client.get(url).raise_for_status().json()['data']
                if not records or len(records)>=500:
                    raise ValueError(url)
                (cache/'trade'/f'{tag}{y}.json').write_text(json.dumps(records),encoding='utf8')
                time.sleep(15)

def geography():
    codes=dict(CODES)
    markets={}
    land=[]
    for feature in read(cache/'countries.geojson')['features']:
        p=feature['properties']
        code=p['ADM0_A3']
        if p['CONTINENT'] not in continents:continue
        num=int(p['ISO_N3'])
        if num>0:codes.setdefault(num,code)
        markets[code]=[MARKETS.get(code,{}).get('name',p['NAME_ZH']),continents[p['CONTINENT']],p['LABEL_X'],p['LABEL_Y'],{}]
        geom=feature['geometry']
        for poly in (geom['coordinates'] if geom['type']=='MultiPolygon' else [geom['coordinates']]):
            land.append('M'+' '.join(f'{x+180:.1f},{85-y:.1f}' for x,y in poly[0])+'Z')
    for num,code,name,area,x,y in [(702,'SGP','新加坡','亚洲',103.8,1.3),(690,'SYC','塞舌尔','非洲',55.5,-4.6),
         (480,'MUS','毛里求斯','非洲',57.5,-20),(470,'MLT','马耳他','欧洲',14.4,35.9),
         (48,'BHR','巴林','亚洲',50.6,26),(344,'HKG','中国香港','亚洲',114.2,22.3),(446,'MAC','中国澳门','亚洲',113.5,22.2),
         (20,'AND','安道尔','欧洲',1.5,42.5),(132,'CPV','佛得角','非洲',-23.5,15),(462,'MDV','马尔代夫','亚洲',73,4)]:
        markets[code]=[name,area,x,y,{}]
        codes[num]=code
    return codes,markets,land

def build():
    codes,markets,land=geography()
    missing=[]
    for year in years:
        for tag,partner in [('all',0),('cn',156)]:
            path=cache/'trade'/f'{tag}{year}.json'
            if not path.exists() and tag=='all':path=root/f'data/comtrade/{year}.json'
            if not path.exists():
                missing.append([year,tag])
                continue
            for row in read(path):
                code=codes.get(row['reporterCode'])
                if code not in markets or code=='CHN':continue
                v=row['primaryValue']
                if (row['period'],row['flowCode'],row['cmdCode'],row['partnerCode'],row['partner2Code'],row['motCode'],row['customsCode'])!=(str(year),'M','870380',partner,0,0,'C00') or not math.isfinite(v) or v<0:
                    raise ValueError((year,code,tag))
                pair=markets[code][4].setdefault(str(year),[None,None])
                index=int(tag=='cn')
                if pair[index] is not None:raise ValueError((code,year,tag))
                pair[index]=v
    markets={c:r for c,r in markets.items() if r[4] or c in MARKETS and c!='CHN'}
    if missing:print('Unavailable:',missing)
    if '--refresh' in sys.argv and missing:raise ValueError(missing)
    for y in years:
        pairs=[r[4].get(str(y),[None,None]) for r in markets.values()]
        print(y,len(markets),sum(a is not None for a,b in pairs),sum(a is not None and b is not None and 0<=b<=a for a,b in pairs))
    tmp=out.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(markets=markets,land=''.join(land),missing=missing),ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    tmp.replace(out)

if __name__=='__main__':
    if '--refresh' in sys.argv:download()
    build()
