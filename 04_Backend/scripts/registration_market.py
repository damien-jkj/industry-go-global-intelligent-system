"""Build a portable, verified monthly JPJ / annual UK registration snapshot."""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean
from datetime import date

BASE = Path(__file__).resolve().parents[1]
CACHE = BASE / 'data/private/jpj'
OUT = BASE.parent / '05_Frontend/src/registrationMarket.json'
JPJ = 'https://storage.data.gov.my/transportation/'
UK = 'https://assets.publishing.service.gov.uk/media/69ef3ecf9ca985145673b9ec/df_VEH0270.csv'


def download(url, target):
    import httpx
    response = httpx.get(url, timeout=120, follow_redirects=True)
    response.raise_for_status()
    temp = target.with_suffix('.part')
    temp.write_bytes(response.content)
    temp.replace(target)


def forecast(values):
    if len(values) < 24 or not sum(values[-12:]):
        return None
    models = {'上月值': lambda a:a[-1], '近三月均值':lambda a:mean(a[-3:]),
              '去年同月':lambda a:a[-12]}
    # Each prediction only sees the history available before its target month.
    errors = {name:sum(abs(fn(values[:i])-values[i]) for i in range(len(values)-12,len(values)))
              for name,fn in models.items()}
    best = min(errors,key=errors.get)
    return dict(model=best,value=round(models[best](values)),
                wape={k:round(100*v/sum(values[-12:]),2) for k,v in errors.items()})


def pack(all_cars, counts):
    if not all_cars or sum(counts.values())>all_cars:
        raise ValueError('Invalid registration totals')
    return [all_cars,[[make,model,n] for (make,model),n in counts.most_common() if n]]


def malaysia(last):
    import duckdb
    expected = {}
    with (CACHE/'registrations_type_fuel.csv').open(encoding='utf-8-sig') as f:
        for row in csv.DictReader(f):
            if row['type']=='car' and row['fuel'] in ('all_fuels','electric'):
                key=(row['date'][:7],row['fuel'])
                if key in expected:
                    raise ValueError(key)
                expected[key]=int(row['registrations'])
    periods={}
    with duckdb.connect() as db:
        for year in range(2004,last+1):
            path=str(CACHE/f'cars_{year}.parquet')
            rows=db.execute("""select strftime(date_reg,'%Y-%m'),count(*),
                count(*) filter(where fuel='electric') from read_parquet(?) group by 1 order by 1""",[path]).fetchall()
            months=[f'{year}-{m:02}' for m in range(1,13) if (f'{year}-{m:02}','all_fuels') in expected]
            if not months or [r[0] for r in rows]!=months or len(months)!=(12 if year<last else int(months[-1][-2:])):
                raise ValueError(f'Missing or inconsistent months: {year}')
            counts=defaultdict(Counter)
            for month,make,model,n in db.execute("""select strftime(date_reg,'%Y-%m'),maker,model,count(*)
                from read_parquet(?) where fuel='electric' group by 1,2,3 order by 1,2,3""",[path]).fetchall():
                counts[month][make or '未标注',model or '未标注']+=n
            for month,total,ev in rows:
                if (total,ev)!=(expected[month,'all_fuels'],expected.get((month,'electric'),0)):
                    raise ValueError(f'JPJ totals disagree: {month}')
                periods[month]=pack(total,counts[month])
    return periods


def britain():
    total=Counter()
    counts=defaultdict(Counter)
    with (CACHE.parent/'uk.csv').open(encoding='latin1') as f:
        for row in csv.DictReader(f):
            if row['BodyType']!='Cars':
                continue
            for year,value in row.items():
                if not year.isdigit():
                    continue
                n=int(value)
                if n<0:
                    raise ValueError(year)
                total[year]+=n
                if row['Fuel']=='BATTERY ELECTRIC':
                    counts[year][row['Make'],row['GenModel']]+=n
    if not total or not counts:
        raise ValueError('Unexpected VEH0270 columns')
    return {y:pack(total[y],counts[y]) for y in sorted(total)}


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--through',type=int,default=date.today().year)
    parser.add_argument('--refresh',action='store_true')
    args=parser.parse_args()
    if args.refresh:
        CACHE.mkdir(exist_ok=True,parents=True)
        download(JPJ+'registrations_type_fuel.csv',CACHE/'registrations_type_fuel.csv')
        for year in range(2004,args.through+1):
            name=f'cars_{year}.parquet'
            download(JPJ+name,CACHE/name)
        download(UK,CACHE.parent/'uk.csv')
    my=malaysia(args.through)
    uk=britain()
    data=dict(MYS=my,GBR=uk,ukFile=UK,forecast=forecast([sum(r[2] for r in p[1]) for p in my.values()]))
    for name,series in [('MYS',my),('GBR',uk)]:
        print(name,len(series),max(series),sum(p[0] for p in series.values()),sum(r[2] for p in series.values() for r in p[1]))
    temp=OUT.with_suffix('.tmp')
    temp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'))+'\n',encoding='utf8')
    temp.replace(OUT)


if __name__=='__main__':
    main()
