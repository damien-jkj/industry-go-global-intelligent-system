"""Dated retail observations. Never a transaction price, tax base or quote."""
import json
from datetime import date
from pathlib import Path

CATALOG = json.loads((Path(__file__).resolve().parents[1] / 'data/retail.json').read_text('utf8'))


def retail_snapshot(country, product, mode, business):
    if (product != 'vehicle' or mode not in ('standard', 'explore')
            or business != '一般贸易出口'):
        return []
    today = date.today().isoformat()
    results = []
    for page in CATALOG:
        if page['country'] != country or page['observed_on'] > today:
            continue
        if page['price_type'] == 'promotion' and page['expires_on'] and today > page['expires_on']:
            continue
        results.append(dict(page, usage='retail_reference_only', reviewed=False))
    return results
