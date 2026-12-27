"""Run from project root. Fetch pinned public tables with --fetch; no upstream JS is executed."""
import csv, html, json, re, sys, zipfile
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import urlretrieve

rev='84eb96ab1a0d50eed63636beea70ee81f00f7adb'
files={'evzip.tmp':'https://codeload.github.com/simonkrauter/Open-EV-Charts/zip/'+rev,
       'evthcsv.tmp':'https://evchu.com/data/ev-sales.csv',
       'evth26.tmp':'https://evchu.com/en/ev-sales/2026','evth25.tmp':'https://evchu.com/en/ev-sales/2025'}
labels=dict(zip('AU BR US IL CN DE UK FR IT ES NL NO SE DK FI PL PT AT CH IE'.split(),
                '澳大利亚 巴西 美国 以色列 中国 德国 英国 法国 意大利 西班牙 荷兰 挪威 瑞典 丹麦 芬兰 波兰 葡萄牙 奥地利 瑞士 爱尔兰'.split(),strict=True))
def unique(pairs):
    if len(dict(pairs))!=len(pairs):raise ValueError('duplicate keys')
    return dict(pairs)

def collect(folder):
    output={}
    with zipfile.ZipFile(folder/'evzip.tmp') as z:
        if z.comment.decode()!=rev:raise ValueError('unexpected source revision')
        for code,name in labels.items():
            path=next(k for k in z.namelist() if k.endswith('/data/data-'+code+'.js'))
            series={}
            for block in z.read(path).decode().split('db.insert')[1:]:
                match=re.match(r'\(db\.countries\.\w+, "(202[56]-(?:Q[1-4]|\d\d))", db.dsTypes.ElectricCarsBy(Model|Brand), ',block)
                if not match:continue
                period,kind=match.groups()
                data=json.loads(block[block.index('{'):block.index('});')+1],object_pairs_hook=unique)
                if period in series or not all(type(n)==int and n>=0 for n in data.values()):raise ValueError((name,period))
                total=sum(data.values())
                rows=[]
                for label,n in data.items():
                    brand,_,model=label.partition('|')
                    if brand.lower()=='other' or not n:continue
                    rows.append([brand,'' if model.lower()=='other' else model,n])
                if rows:
                    series[period]=dict(total=total,rows=rows,source=block[:block.index('{')].split(kind+', ',1)[1].strip().strip(',"'))
            if not any(p.startswith('2026') for p in series):raise ValueError(name)
            output[code]=dict(name=name,series=series)
    series={}
    for yr in ('2025','2026'):
        text=(folder/('evth'+yr[-2:]+'.tmp')).read_text(encoding='utf8')
        if yr=='2026' and 'January to November 2026' not in text:raise ValueError('Thai period changed')
        with (folder/'evthcsv.tmp').open(encoding='utf8') as f:
            total=sum(int(r['bev_registrations']) for r in csv.DictReader(f) if r['year']==yr)
        pairs=re.findall(r'href="/en/brand/([^/"]+)/[^"]+">([^<]+)</a><span class="\w+_units">([\d,]+)</span>',text)
        models={(slug,html.unescape(label)):int(n.replace(',','')) for slug,label,n in pairs}
        rows=[]
        for (slug,label),n in models.items():
            brand=' '.join(label.split()[:len(slug.split('-'))]) if label.lower().startswith(slug.replace('-',' ')) else label.split()[0]
            rows.append([brand,label[len(brand):].strip(),n])
        print(yr,len(rows),sum(r[2] for r in rows),total)
        if not 0<sum(r[2] for r in rows)<=total:raise ValueError('Thai totals')
        series[yr]=dict(rows=rows,total=total,source=files['evth'+yr[-2:]+'.tmp'])
    output['TH']=dict(name='泰国',series=series)
    return output

if __name__=='__main__':
    with TemporaryDirectory(dir='.') as tmp:
        folder=Path('.')
        if '--fetch' in sys.argv:
            folder=Path(tmp)
            for k,url in files.items():urlretrieve(url,folder/k)
        markets=collect(folder)
    print(len(markets),sum(len(v['series']) for v in markets.values()),sum(len(p['rows']) for v in markets.values() for p in v['series'].values()))
    Path('05_Frontend/src/brandCoverage.json').write_text(json.dumps(markets,ensure_ascii=False,separators=(',',':')),encoding='utf8')
