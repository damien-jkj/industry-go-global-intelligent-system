"""Run from 04_Backend with python scripts/import_th_registrations.py [model_monthly.csv]."""
import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from urllib.request import urlopen

URL = 'https://raw.githubusercontent.com/sunJirapath/thai-auto-data/main/summaries/model_monthly.csv'
OUT = Path(__file__).resolve().parents[1] / 'data/th_registrations.json'
MODELS = {'mg-mg4':'MG4','byd-dolphin':'BYD DOLPHIN','aion-ut':'AION UT','byd-atto-1':'BYD ATTO 1'}


def extract(raw):
    months = {name:{} for name in MODELS.values()}
    for row in csv.DictReader(io.StringIO(raw.decode('utf-8-sig'))):
        name = MODELS.get(row['model_id'])
        if not name:
            continue
        date, count = row['period'], row['units']
        if (not re.fullmatch(r'20\d\d-(0[1-9]|1[0-2])',date) or not count.isdecimal()
                or date in months[name] or row['brand_id'] != row['model_id'].split('-')[0]):
            raise ValueError((name,date,count))
        months[name][date] = int(count)
    if not all(months.values()):
        raise ValueError('Incomplete model coverage')
    return dict(source=URL, sha256=hashlib.sha256(raw).hexdigest(),
                credit='Thailand Department of Land Transport (DLT) / sunJirapath, thai-auto-data',
                license='https://creativecommons.org/licenses/by/4.0/',
                changes='Selected four model IDs, normalized labels, retained monthly registrations only.',
                months=months)


if __name__ == '__main__':
    raw = Path(sys.argv[1]).read_bytes() if len(sys.argv)>1 else urlopen(URL,timeout=30).read()
    data = extract(raw)
    if OUT.exists():
        for model, previous in json.loads(OUT.read_text())['months'].items():
            if previous.keys() - data['months'][model].keys():
                raise ValueError('Missing months for '+model)
    temp = OUT.with_suffix('.tmp')
    temp.write_text(json.dumps(data,indent=2,sort_keys=True)+'\n')
    temp.replace(OUT)
