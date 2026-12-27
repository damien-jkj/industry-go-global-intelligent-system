"""Run from repo root with the TSV path as argument. EEA via Greenpeace Investigativ."""
import csv, hashlib, json, sys
from collections import Counter, defaultdict
from pathlib import Path

source='https://github.com/gpinvestigativ/EEA-CO2-emissions-passenger-cars/blob/master/aggregated-classified.tsv'
codes='AT AUT 奥地利 BE BEL 比利时 BG BGR 保加利亚 CY CYP 塞浦路斯 CZ CZE 捷克 DE DEU 德国 DK DNK 丹麦 EE EST 爱沙尼亚 ES ESP 西班牙 FI FIN 芬兰 FR FRA 法国 GR GRC 希腊 HR HRV 克罗地亚 HU HUN 匈牙利 IE IRL 爱尔兰 IS ISL 冰岛 IT ITA 意大利 LT LTU 立陶宛 LU LUX 卢森堡 LV LVA 拉脱维亚 MT MLT 马耳他 NL NLD 荷兰 NO NOR 挪威 PL POL 波兰 PT PRT 葡萄牙 RO ROU 罗马尼亚 SE SWE 瑞典 SI SVN 斯洛文尼亚 SK SVK 斯洛伐克'.split()
markets={a:(b,c) for a,b,c in zip(*[iter(codes)]*3)}
aliases={'TESLA MOTORS':'TESLA','BMW I':'BMW','VW':'VOLKSWAGEN','VOLKSWAGEN, VW':'VOLKSWAGEN','VOLKSWAGENVWVW':'VOLKSWAGEN','MERCEDES BENZ':'MERCEDES-BENZ'}
def clean(s):
    return ' '.join(s.upper().split()) if s.strip() and '�' not in s else '未标明'

path=Path(sys.argv[1])
if hashlib.sha256(path.read_bytes()).hexdigest()!='e4e51a2e660bc2c53099033a10700f038427a6468029f43f30d6be9bb0d2a5da':
    raise ValueError('Unexpected release')
all_rows=Counter()
bev=defaultdict(Counter)
with path.open(encoding='utf8',newline='') as f:
    for r in csv.DictReader(f,delimiter='\t'):
        if r['Country'] not in markets:continue
        key=r['Country'],r['year']
        n=int(r['count'])
        all_rows[key]+=n
        if r['Ft'].strip().lower()=='electric' and n>0:
            make=clean(r['Mk'])
            bev[key][aliases.get(make,make),clean(r['Cn'])]+=n
data={}
for (country,year),rows in sorted(bev.items()):
    code,label=markets[country]
    data.setdefault(code,dict(name=label,series={}))['series'][year]=[all_rows[country,year],[[a,b,n] for (a,b),n in rows.most_common()]]
print(len(data),len(bev),sum(map(len,bev.values())),sum(sum(c.values()) for c in bev.values()))
print([(k,v['series']['2019'][1][:1]) for k,v in data.items() if '2019' in v['series']][:8])
Path('05_Frontend/src/registrationHistory.json').write_text(json.dumps(data,ensure_ascii=False,separators=(',',':')),encoding='utf8')
