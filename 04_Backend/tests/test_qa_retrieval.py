"""Offline business-language checks against the same frozen records as the demo."""
import json
from pathlib import Path
from unittest.mock import patch

import pytest

from app.admission import admit
from app.qa_tools import assist,focus_evidence
from app.routes import Question

ROWS=json.loads((Path(__file__).parents[1]/'data/sources.json').read_text(encoding='utf-8-sig'))


def question(q,mode='explore'):
    return Question(country='泰国',industry='新能源汽车',review_mode=mode,question=q,strategy='lookup')


def lookup(q,mode='explore',rows=ROWS):
    with patch('app.qa_service.httpx.post',side_effect=AssertionError):
        result=assist(question(q,mode),rows)
    ids={r['id'] for r in result['evidence']}
    assert not result['model_used']
    assert all(i['source_ids'] and set(i['source_ids'])<=ids for i in result['direct_answers'])
    assert all(not step['source_id'] or step['source_id'] in ids
               for step in result['query_preprocessing']['retrieval_steps'])
    return result,ids


@pytest.mark.parametrize('q,expected',[
    ('泰国卖得怎么样？',{'OWID-EV-THA-2025'}),
    ('在印尼车子怎么上牌？谁能把车进口进来？',{'ID-POLRI-CBU-2021','ID-DJBC-NIB'}),
    ('泰国想做分销，维修保养怎么办',{'TH-GUIDE-CHANNEL','TH-GUIDE-SELLING'}),
    ('泰国MG4和AION UT分别卖多少钱',{'QA-RETAIL-TH-MG4','QA-RETAIL-TH-UT'}),
    ('印尼海豚哪个版本便宜',{'QA-RETAIL-ID-BYD'}),
    ('从中国发车去泰国，拿到E证就能免税吗',{'CUSTOMS-ACFTA-FORME'}),
    ('印尼的海关怎么给车定价？什么时候用哪天的税率？',{'ID-DJBC-CIF','ID-DJBC-PIB'}),
    ('泰国的充电桩够不够，进口还需要什么检测？',{'EVAT-CHARGING-20260731','TH-DLT-EV-TYPE-2565'}),
    ('去泰国做生意，当地卖车和修车有没有门槛？',{'TH-GUIDE-CHANNEL','TH-GUIDE-SELLING'}),
])
def test_business_phrasing(q,expected):
    result,ids=lookup(q)
    assert expected<=ids
    assert all(r['country'] in result['markets'] for r in result['evidence'])


def test_second_hop_requires_trigger_and_country():
    q='印尼新车上牌'
    result,ids=lookup(q)
    assert any(t.get('via')=='车辆登记' for t in result['query_preprocessing']['retrieval_steps'])
    without=[dict(r,summary='车辆登记材料') if r['id']=='ID-POLRI-CBU-2021' else r for r in ROWS]
    assert lookup(q,rows=without)[1]=={'ID-POLRI-CBU-2021'}
    assert not lookup(q,'strict')[1]
    result,ids=lookup(q,'standard')
    assert not ids and result['suggest_explore']


def test_no_model_access_to_disallowed_evidence():
    for mode in ('standard','strict'):
        body=question('上牌和进口资质',mode).model_copy(update={'country':'印度尼西亚'})
        assert not focus_evidence(body,admit(ROWS,mode),ROWS)
    body=question('泰国上牌和车型检测')
    assert len(focus_evidence(body,admit(ROWS,'explore'),[]))<=5


def test_missing_topic_does_not_hide_sales():
    result,ids=lookup('2025年印尼电动车销量、充电站有多少')
    assert 'OWID-EV-IDN-2025' in ids
    assert '115,300' in result['answer']
    assert any('充电站点' in s for s in result['gaps'])


def test_catalog_country_variant_and_year():
    result,ids=lookup('印尼比亚迪海豚售价','standard')
    assert ids=={'QA-RETAIL-ID-BYD'}
    assert 'ATTO' not in result['answer'] and '雅加达' in result['answer']
    assert not lookup('2025年泰国MG4售价多少')[1]
    assert not lookup('印尼MG4指导价')[1]
    assert not lookup('泰国MG4标价','strict')[1]
    assert not lookup('泰国特斯拉售价')[1]


def test_origin_catalog_scope_and_references():
    q='印尼整车Form E申报要补交吗'
    result,ids=lookup(q)
    filing=next(r for r in result['evidence'] if r['id'].endswith('-FILING'))
    assert len(filing['references'])==2
    assert all(r['url'].startswith('https://') for r in filing['references'])
    assert not lookup(q,'standard')[1]
    for text in ('泰国整车Form E补交','印尼二手车Form E申报','印尼RCEP原产资格','2020年印尼整车Form E提交'):
        assert not any(i.endswith('-FILING') for i in lookup(text)[1])


def test_missing_topics_reported_individually():
    result,ids=lookup('新能源汽车在印尼卖得怎么样？当地税费、准入和渠道呢？')
    assert {'OWID-EV-IDN-2025','ID-EV-PMK10-2024'}<=ids
    steps={s['topic']:s for s in result['query_preprocessing']['retrieval_steps']}
    assert steps['分销渠道']['stage']=='未匹配'
    assert steps['车辆检测与认证']['source_id']
    assert '消费税' in ''.join(result['gaps'])


def test_broad_requests_do_not_silently_truncate_for_paid_model():
    q=question('泰国新能源车卖得好不好，税费怎么算，充电网络怎么样？MG4售价多少？')
    with patch('app.qa_service.httpx.post',side_effect=AssertionError):
        r=assist(q.model_copy(update={'strategy':'assisted'}),ROWS)
    assert len(r['evidence'])>5 and '拆分' in r['notice']
