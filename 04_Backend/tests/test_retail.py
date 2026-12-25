from datetime import date

import pytest
from app import retail
from scripts.check_retail import compare, extract
from test_auth_versions import session
from test_product_screening import screen


def test_market_and_product_boundaries(monkeypatch):
    class AsOf(date):
        @classmethod
        def today(cls):
            return date(2026, 12, 25)
    monkeypatch.setattr(retail, 'date', AsOf)
    c = session('enterprise')
    thai = screen(c, review_mode='standard')
    pages = thai['retail_references']
    assert [p['price_type'] for p in pages] == ['list', 'promotion']
    assert [r['amount'] for p in pages for r in p['offers']] == [669900,749900,489900,589900]
    assert all(p['currency']=='THB' and not p['reviewed'] for p in pages)
    assert not thai['evidence'] and thai['tariff_rate'] is None
    idn, = screen(c, 2)['retail_references']
    assert idn['currency']=='IDR' and idn['market']=='雅加达'
    assert len(idn['offers']) == 5 and idn['price_type']=='otr'
    assert all(r['warranty'] is None for r in idn['offers'] if r['model']=='BYD ATTO 1')
    assert not screen(c, 1)['retail_references']
    assert not screen(c, review_mode='strict')['retail_references']
    assert not screen(c, business='当地生产投资')['retail_references']
    assert not screen(c, country='新加坡')['retail_references']


def test_expired_or_future_snapshot(monkeypatch):
    page = dict(retail.CATALOG[1], observed_on='2000-01-01', expires_on='2001-01-01')
    monkeypatch.setattr(retail, 'CATALOG', [page,dict(page, observed_on='2999-01-01', expires_on=None)])
    assert not retail.retail_snapshot('泰国','vehicle','standard','一般贸易出口')


def test_detect_price_and_term_changes():
    page = retail.CATALOG[1]
    html = 'AION UT ' + ' '.join(
        f"{r['trim']} ราคา {r['amount']:,} บาท ราคาพิเศษไม่รวม Home Charger" for r in page['offers'])
    compare(page,html)
    for new in (html.replace('489,900','479,900'),html.replace('Home Charger','other'),html+' '+html.replace('489,900','479,900')):
        with pytest.raises(ValueError):
            compare(page, new)
    with pytest.raises(ValueError):
        extract('ID-BYD', 'OTR Bali (IDR)')
