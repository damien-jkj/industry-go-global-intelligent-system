import json
from pathlib import Path
from app.qa_service import retrieve
from app.decision_service import valid_metric

ROOT=Path(__file__).resolve().parents[1]
def rows():return json.loads((ROOT/'data/sources.json').read_text(encoding='utf-8-sig'))

def test_added_evidence_preserves_dates_source_levels_and_units():
    data={r['id']:r for r in rows()}
    tax=data['BOI-EXCISE-CBU-20261120']
    assert '消费税' in tax['scope'] and '不是进口关税' in tax['scope']
    assert tax['effectiveFrom']=='2027-01-01' and '细则待核验' in tax['legalStage']
    assert data['RD-VAT-807-2026']['effectiveTo']=='2027-09-30'
    metrics=data['EVAT-CHARGING-20260731']['observations']
    assert all(valid_metric(m) for m in metrics)
    assert sum(m['value'] for m in metrics if any(s in m['metric'] for s in ('CCS2','CHAdeMO','Type 2')))==14936
    assert all(r['reviewStatus']=='待人工复核' and r['reviewedAt'] is None for r in data.values() if r.get('accessedAt')=='2026-11-30')

def test_broad_market_question_keeps_official_policy_and_charging_among_papers():
    question='2027 年进入泰国市场，比较整车出口、本地组装，消费者购买偏好、市场规模、充电基础设施和政策条件'
    base=rows();policy=next(r for r in base if r['id']=='BOI-EXCISE-CBU-20261120')
    market=next(r for r in base if r.get('country')=='泰国' and r.get('observations') and '销量' in r['summary'])
    charging=next(r for r in base if r['id']=='EVAT-CHARGING-20260731')
    papers=[{'id':f'PAPER-{n}','country':'泰国','industry':'新能源汽车','kind':'学术研究与行业调查','title':question,'summary':question,'scope':'消费者调查，无法证明现行税法','research':{'abstract':question},'reviewStatus':'AI审核通过'} for n in range(20)]
    direct,_=retrieve(question,'泰国','新能源汽车',papers+[policy,market,charging])
    ids={r['id'] for r in direct}
    assert {policy['id'],market['id'],charging['id']}<=ids
    assert len(direct)<=5 and len(ids)==len(direct)
    assert any(r.get('research') for r in direct)

def test_charging_statistics_can_be_retrieved_without_market_keyword():
    data=rows();direct,_=retrieve('泰国充电站与 CCS2 充电接口有多少','泰国','新能源汽车',data)
    assert any(r['id']=='EVAT-CHARGING-20260731' for r in direct)

def test_single_legal_question_does_not_use_research_as_law():
    direct,_=retrieve('2027 进口整车消费税税率和法规','泰国','新能源汽车',rows())
    assert direct and not any(r.get('research') for r in direct)
    assert any(r['id']=='BOI-EXCISE-CBU-20261120' for r in direct)

def test_single_research_question_keeps_research_ranking():
    record={'id':'STUDY','country':'泰国','industry':'新能源汽车','title':'消费者偏好调查','summary':'消费者研究','research':{'abstract':'consumer survey'}}
    direct,_=retrieve('消费者偏好调查','泰国','新能源汽车',[record])
    assert direct==[record]
