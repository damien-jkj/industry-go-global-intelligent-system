"""Read-only comparison of the bundled price cards with brand websites."""
import re
import sys
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.refresh_service import TextOnly
from app.retail import CATALOG

URLS = {
    'TH-MG4': 'https://www.mgcars.com/th/cars/mg4-my2026',
    'TH-UT': 'https://www.gacgroup.com/th-th/hatchback/aion-ut',
    'ID-BYD': 'https://www.byd.com/id/pricelist',
}


def extract(key, html):
    prices = {}

    def add(model, trim, amount, dated=None):
        amount = int(amount.replace(',', '').replace('.', ''))
        if not amount or (model, trim) in prices and prices[model, trim] != (amount, dated):
            raise ValueError('zero or conflicting price')
        prices[model, trim] = amount, dated

    if key == 'TH-MG4':
        text = html.replace(chr(92), '')
        if '"headingEn":"MG4 MY2026"' not in text:
            raise ValueError('missing MG4 model')
        for variant, trim, amount in re.findall(
                r'"id":(31[23]),"title":"([^"]+)","price":"([0-9,]+)"', text):
            if trim != {'313':'D STANDARD RANGE','312':'X LONG RANGE'}[variant]:
                raise ValueError('MG trim changed')
            add('MG4 MY2026', trim, amount)
    elif key == 'TH-UT':
        parser = TextOnly()
        parser.feed(html)
        text = ' '.join(' '.join(parser.parts).split())
        if 'AION UT' not in text:
            raise ValueError('missing AION UT model')
        for trim, amount in re.findall(
                r'(420 Standard|500 Premium) ราคา ([0-9,]+) บาท ราคาพิเศษไม่รวม Home Charger', text):
            add('AION UT', trim, amount)
    elif key == 'ID-BYD':
        if 'OTR Jakarta (IDR)' not in html:
            raise ValueError('market or currency changed')
        for model, trim, variant, amount, dated in re.findall(
                r"name:'(BYD Atto 1|Byd Dolphin)',type:'([^']+)',rangeType:'([^']+)'"
                r"[^{}]{0,550}?price:'Rp([0-9.]+)',pricePer:'([^']+)'", html):
            add(model.upper(), trim + ' · ' + variant, amount, dated)
    if not prices:
        raise ValueError('no matching price rows')
    return prices


def compare(page, html):
    expected = {(r['model'], r['trim']): (r['amount'], r['price_date']) for r in page['offers']}
    if len(expected) != len(page['offers']) or extract(page['id'], html) != expected:
        raise ValueError('price, configuration or date changed')


def main():
    failed = False
    for page in CATALOG:
        key = page['id']
        try:
            if page['url'] != URLS[key]:
                raise ValueError('unexpected source')
            response = httpx.get(URLS[key], timeout=20, follow_redirects=False)
            response.raise_for_status()
            compare(page, response.text)
            print(key, len(page['offers']), '条配置、金额和日期与收录值一致')
        except (httpx.HTTPError, ValueError, KeyError) as error:
            failed = True
            print(key, '需复查', error)
    return int(failed)


if __name__ == '__main__':
    sys.exit(main())
