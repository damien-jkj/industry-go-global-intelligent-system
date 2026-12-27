"""E2 verifies upstream data, not the future report renderer or product rules."""
import json
from pathlib import Path

import pytest

from test_auth_versions import session

FIXTURE = json.loads((Path(__file__).parent / 'fixtures/report_cases.json').read_text(encoding='utf8'))
CASES = FIXTURE['cases']


def post(client, path, payload):
    return client.post('/api/' + path, json=payload).raise_for_status().json()


@pytest.mark.parametrize('case', CASES, ids=lambda x: x['id'])
def test_report_evidence_inputs(case):
    client = session('enterprise')
    facts = {**FIXTURE['defaults'], **case['input']}
    expected = case['expected']
    country = facts['country']
    scope = dict(countries=[country], industry=facts['industry'],
                 focus=facts['product'], review_mode=facts['review_mode'])
    scan = post(client, 'decision/scan', scope)
    annual = post(client, 'decision/research', dict(scope, year=facts['market_year']))
    assert scan['review_mode'] == 'standard' and annual['year'] == facts['market_year']
    market, = annual['markets']
    assert market['country'] == country
    fields = {(name, unit): i for i,(name,unit,_) in enumerate(annual['fields'])}
    references = set()
    for name, unit, key in [('电动乘用车销量','辆','sales'), ('电动车占新车销量','%','sales_share_pct'),
                             ('电动乘用车保有量','辆','stock'), ('电动车占在用汽车比例','%','stock_share_pct')]:
        if facts['product_type']=='battery' and key!='sales':
            continue
        idx = fields[name,unit]
        cell = market['cells'][idx]
        assert not cell['conflict']
        value = expected['context_sales'] if facts['product_type']=='battery' else expected[key]
        assert cell['value'] == value
        for item in cell['items']:
            card = scan['sources'][item['id']]
            assert card['country']==country and card['version']>=1 and card['url'].startswith('https://')
            assert card['admission'] in ('rule','human')
            source = client.get('/api/sources/'+item['id']).raise_for_status().json()
            assert source['version']==card['version']
            assert any(o['metric']==name and o['unit']==unit and o['period']==str(annual['year'])
                       and o['value']==item['value'] for o in source['observations'])
            references.add(item['id'])
        if key=='sales' and facts['product_type']=='vehicle':
            assert expected['sales_source'] in {i['id'] for i in cell['items']}
            previous = next(v for v in market['history'][idx] if v['year']==annual['year']-1)
            assert previous['value']==expected['previous_sales']
            assert market['growth']==expected['growth_pct']
            assert round((value / previous['value'] - 1) * 100, 2)==market['growth']
    print(case['id'], 'market references', len(references))
    # Probe the existing endpoint separately. Its references are not approved report facts.
    screening = post(client,'compliance/screen',dict(country=country,industry=facts['industry'],
                                                      product=facts['product']))
    if screening['scope']=='country_industry_reference_only':
        assert screening['product_match_verified'] is False
        assert screening['tariff_rate'] is None and screening['eligibility'] is None
    print(case['id'], screening['scope'],len(screening['evidence']))


def test_country_switch_and_strict_scope():
    client=session('enterprise')
    def scan(country,mode):
        return post(client,'decision/scan',dict(countries=[country],industry='新能源汽车',
                                                 review_mode=mode,focus='全新纯电乘用整车'))['sources']
    th=scan('泰国','standard')
    indonesia=scan('印度尼西亚','standard')
    assert th and indonesia and th.keys().isdisjoint(indonesia)
    assert all(r['country']=='印度尼西亚' for r in indonesia.values())
    for country in ['泰国','印度尼西亚']:
        strict=scan(country,'strict')
        assert all(r['reviewStatus']=='已人工复核' for r in strict.values())
        print(country, 'strict evidence',len(strict))
