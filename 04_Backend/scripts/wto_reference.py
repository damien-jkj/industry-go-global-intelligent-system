"""Build the small, offline WTO reference used by the market-entry screen."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import io
import json
import os
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import httpx

BASE = 'https://api.wto.org/ttd-standard/reference/'
PATHS = ('hs-products', 'data-availability/overall')
OUTPUT = Path(__file__).resolve().parents[1] / 'data/wto_reference.json'
CODES = {'870380': '仅由电动机驱动', '870360': '插电混动（点燃式发动机）',
         '870370': '插电混动（压燃式发动机）'}
MARKETS = {'C764': '泰国', 'C360': '印度尼西亚'}


def build(products, overall, day):
    def rows(raw):
        return csv.DictReader(io.StringIO(raw.decode('utf-8-sig')))

    found = {}
    for r in rows(products):
        code = r['product_code']
        if code not in CODES or r['classification_version'] != 'HS22':
            continue
        if (code in found or r['classification'] != 'HS' or r['aggregation_level'] != '6'
                or r['id'] != 'hs22-' + code or not r['description_en'].strip()):
            raise ValueError('Invalid HS product')
        found[code] = dict(label=CODES[code], id=r['id'])
    if found.keys() != CODES.keys():
        raise ValueError('Missing HS products')
    markets = {name: {'MFN': {}, 'NON-MFN': {}} for name in MARKETS.values()}
    for r in rows(overall):
        country, kind = MARKETS.get(r['reporter_code']), r['data_type']
        if not country or kind not in markets[country]:
            continue
        year, source = r['year'], r['coverage'].strip()
        if not (len(year)==4 and year.isdigit() and source in ('N/A','WTO IDB','Multiple')):
            raise ValueError('Check new WTO coverage format or source')
        if markets[country][kind].setdefault(year, source) != source:
            raise ValueError('Conflicting coverage')
    for entries in markets.values():
        for kind, years in entries.items():
            eligible = [y for y, value in years.items() if value != 'N/A']
            if not eligible:
                raise ValueError('No coverage for '+kind)
            latest = max(eligible)
            entries[kind] = dict(year=latest, source=years[latest])
    return dict(as_of=day, version='HS22', products=found, markets=markets,
                sources=[dict(url=BASE+p,sha256=hashlib.sha256(b).hexdigest())
                         for p,b in zip(PATHS,(products,overall))])


def fetch(path):
    key = os.environ.get('WTO_TTD_KEY','').strip()
    if not key:
        raise SystemExit('Set WTO_TTD_KEY first')
    with httpx.Client(timeout=60,follow_redirects=False,trust_env=False) as client:
        r = client.get(BASE+path,headers={'Ocp-Apim-Subscription-Key':key})
        r.raise_for_status()
        return r.content


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--csv', nargs=2, type=Path, metavar=('HS', 'OVERALL'))
    args = parser.parse_args()
    if args.csv:
        data = [p.read_bytes() for p in args.csv]
        day = datetime.fromtimestamp(min(p.stat().st_mtime for p in args.csv),timezone.utc).date()
    else:
        with ThreadPoolExecutor(2) as pool:
            data = list(pool.map(fetch,PATHS))
        day = datetime.now(timezone.utc).date()
    snapshot = build(*data, day.isoformat())
    temp = OUTPUT.with_suffix('.json.tmp')
    temp.write_text(json.dumps(snapshot,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    temp.replace(OUTPUT)
