import json
from unittest.mock import patch
import httpx
import pytest
from app.routes import Question
from app.qa_tools import assist
from app.market_measures import SALES, SHARE, POINTS
from app.decision_service import build_scan

def record(sid,country,metric,unit,**data):
    return dict(id=sid,country=country,industry='新能源汽车',title=country+metric,
                summary='年度统计',reviewStatus='已人工复核',kind='市场数据',version=1,
                observations=[dict(metric=metric,unit=unit,period=period,basis='统计值',value=value)
                              for period,value in data.items()])

TH=record('th','泰国',SALES,'辆',**{'2024':80400,'2025':138000})
ID=record('id','印度尼西亚',SALES,'辆',**{'2024':40000,'2025':115300})
MIX=[TH,ID,record('share','泰国',SHARE,'%',**{'2024':13,'2025':23}),
     record('points','泰国',POINTS,'个',**{'2025':11900})]


def ask(q,rows=MIX,history=(),mode='standard',strategy='lookup'):
    messages=[dict(role=role,content=text) for item in history
              for role,text in [('user',item),('assistant','上一轮错误数字 999999')]]
    body=Question(question=q,country='泰国',industry='新能源汽车',strategy=strategy,
                  review_mode=mode,history=messages)
    return assist(body,rows)


def test_lookup_never_calls_model(monkeypatch):
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    with patch('app.qa_service.httpx.post',side_effect=AssertionError):
        result=ask('2025年电动车卖了多少辆？')
    assert '138,000 辆' in result['answer'] and result['evidence']==[dict(TH,admission='human')]
    assert not result['model_used']


def test_trend_share_and_comparison():
    answer=ask('近两年市场规模趋势')['answer']
    assert '+71.6%' in answer and '+10.00 个百分点' in answer
    result=ask('比较泰国和印尼2025年销量')
    assert '22,700 辆' in result['answer']
    assert set(result['direct_answers'][0]['source_ids'])=={'th','id'}


def test_context_retrieves_again_and_changes_topic():
    past=['泰国2025年销量','那印尼呢？']
    result=ask('那2024年呢？',history=past)
    assert '40,000 辆' in result['answer'] and result['evidence']==[dict(ID,admission='human')]
    assert '999999' not in result['answer']
    assert '11,900 个' in ask('充电接口有多少？',history=past)['answer']


def test_scope_country_and_evidence_modes():
    assert '合并纯电和插混' in ask('2025 年纯电车销量')['scope_note']
    assert not ask('比亚迪销量')['evidence']
    assert not ask('2028 年销量')['evidence']
    assert not ask('2025 年销量',rows=[dict(TH,reviewStatus='待人工复核')],mode='strict')['evidence']
    assert not ask('2025 年销量',rows=[TH,record('other','泰国',SALES,'辆',**{'2025':2})])['evidence']
    assert not ask('2025 年销量',rows=[record('units','泰国',SALES,'万辆',**{'2025':13.8})])['evidence']


def test_real_gap_not_inferred_from_sales():
    result=ask('供需缺口有多大？')
    assert '缺少同产品' in result['gaps'][0]
    scan=build_scan(['泰国'],'新能源汽车',MIX,review_mode='standard')['markets'][0]
    assert not scan['gaps'] and len(scan['market_context'])==3
    pair=[]
    for role,value in [('demand',200),('supply',100)]:
        row=record(role,'泰国','可用数量','辆',**{'2025':value})
        row['observations'][0].update(role=role,product='乘用车',geography='泰国',coverage='全国',
                                      comparison_key='x',quantity_basis='available_quantity')
        pair.append(row)
    assert '200 − 可用供给 100 = 100 辆' in ask('供需缺口',rows=pair)['answer']


def test_tariffs_no_false_sales_and_no_automatic_escalation():
    policy=dict(TH,id='rule',reviewStatus='待人工复核',observations=[],kind='政策公告',
                title='优惠税率及原产资格',summary='核对原产证明。')
    with patch('app.qa_service.httpx.post',side_effect=AssertionError):
        result=ask('从中国出口纯电乘用车关税多少？',rows=MIX+[policy],strategy='assisted')
    assert not result['evidence'] and result['suggest_explore']
    assert ask('关税多少？',rows=MIX+[policy],mode='explore')['evidence']==[policy]


@pytest.mark.parametrize('status',[200,429])
def test_dedicated_qa_model_one_request_with_fallback(monkeypatch,status):
    monkeypatch.setenv('LLM_ENABLED','0')
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    response=dict(direct_answers=[dict(text='核对销量',source_ids=['th'])],analogies=[],gaps=[],tips=[])
    resp=httpx.Response(status,request=httpx.Request('POST','https://test.invalid'),
                        json={'choices':[{'message':{'content':json.dumps(response)}}]})
    with patch('app.qa_service.httpx.post',return_value=resp) as request:
        result=ask('泰国2025年销量',strategy='assisted')
        assert request.call_count==1
        assert request.call_args.kwargs['json']['max_tokens']==3200
        assert result['model_used']==(status==200)
        if status!=200:assert result['model_attempted'] and '138,000' in result['answer']


def test_compare_table_and_growth_are_traceable():
    answer=ask('泰国和印尼哪个更适合出海？')
    rows=[x['measurement'] for x in answer['direct_answers'] if 'measurement' in x]
    assert {r['market'] for r in rows}=={'泰国','印度尼西亚'}
    assert '22,700' in answer['answer'] and '+71.6%' in answer['answer']
    assert all(x['source_ids'] for x in answer['direct_answers'])


def test_custom_provider_key_cannot_be_forwarded(monkeypatch):
    monkeypatch.setenv('LLM_ENABLED','1')
    monkeypatch.setenv('LLM_BASE_URL','https://test.invalid')
    monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic')
    with patch('app.qa_service.httpx.post',side_effect=AssertionError):
        result=ask('泰国销量',strategy='assisted')
    assert not result['model_used'] and '未配置' in result['notice']


def test_followup_retains_all_compared_years_in_either_order():
    for years in ['2025年比2024年','2024年到2025年']:
        past=['泰国'+years+'销量增长多少？']
        result=ask('那印尼呢？',history=past)
        assert '2025 年 115,300' in result['answer'] and '2024 年 40,000' in result['answer']
        assert '2023' not in result['answer']
        assert '2025' not in ask('那2024年呢？',history=past)['answer']


@pytest.mark.parametrize('question,reason',[
    ('2025年泰国MG4销量','车型'),('2025年海豚卖了多少辆','车型'),
    ('泰国2025年12 月销量','全年'),('2025年泰国Q1销量','全年'),
    ('泰国上半年销量','全年'),('昨天卖了多少辆','全年'),
    ('曼谷销量','全国'),('泰国BYD市占率','品牌'),
])
def test_no_national_annual_substitution(question,reason):
    with patch('app.qa_service.answer_question',side_effect=AssertionError):
        result=ask(question,strategy='assisted')
    assert not result['direct_answers'] and not result['model_used']
    assert any(reason in note for note in result['gaps'])


def test_annual_range_and_granularity_followup():
    assert '138,000' in ask('2024年到2026年销量')['answer']
    assert '71.6%' in ask('泰国2025年销量和去年相比呢')['answer']
    assert not ask('那Q1呢？',history=['泰国2025年销量'])['direct_answers']
    assert '138,000' in ask('2025年泰国全年销量')['answer']
    assert not ask('2020年至2025年销量')['direct_answers']


def test_missing_lookup_has_directions_not_evidence():
    first='泰国MG4一季度销量'
    result=ask(first)
    guide=result['lookup_guide']
    assert not result['evidence'] and not result['direct_answers']
    assert '首次登记' in guide['text'] and '当月值' in guide['text']
    assert len(guide['links'])==1 and 'dlt.go.th' in guide['links'][0]['url']
    assert len(guide['prompts'])==2
    annual,price=[ask(prompt,history=[first]) for prompt in guide['prompts']]
    assert '138,000' in annual['answer'] and not annual['lookup_guide']
    assert price['direct_answers'][0]['retail']
    assert 'gaikindo.or.id' in ask('印尼海豚销量')['lookup_guide']['links'][0]['url']
    assert not ask(first,mode='strict')['lookup_guide']['prompts']


def test_lookup_guide_respects_data_gaps():
    assert '可交付量' in ask('泰国供需缺口')['lookup_guide']['text']
    assert '税号' in ask('HS 99999999税率')['lookup_guide']['text']
    assert not ask('泰国2025年销量')['lookup_guide']


def test_thailand_registrations_isolated_from_sales():
    q='泰国MG4 2025年Q1'
    result=ask(q+'销量')
    assert not result['evidence'] and not result['direct_answers']
    assert result['registrations']['total']==2122
    direct=ask(q+'登记量',strategy='assisted')
    assert not direct['model_used'] and '2,122' in direct['answer']
    assert [r['units'] for r in direct['registrations']['rows']]==[1113,321,688]
    assert ask('泰国2025年AION UT登记量')['registrations']['total'] is None
    for other in ['印尼MG4 2025年Q1','泰国曼谷MG4 2025年Q1','泰国MG4 2025年Q1和Q2']:
        assert not ask(other+'销量').get('registrations')
    assert not ask(q+'销量',mode='strict').get('registrations')


def test_thailand_snapshot_rejects_duplicate_month():
    from scripts.import_th_registrations import extract
    with pytest.raises(ValueError,match='MG4'):
        extract(b'period,model_id,brand_id,units\n'+b'2025-01,mg-mg4,mg,1113\n'*2)


def test_default_trend_prompt_has_calculations_and_preserves_table(monkeypatch):
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    response=dict(direct_answers=[dict(text='销量与份额同步增长',source_ids=['th','share'])],
                  analogies=[],gaps=[],tips=[])
    with patch('app.qa_service.model_json',return_value=response) as model:
        r=ask('近两年市场规模和销量趋势如何？',strategy='assisted')
    assert model.call_count==1 and r['model_used']
    prompt=json.loads(model.call_args.args[0][1]['content'])
    assert prompt['annual_calculations']==r['annual_metrics']
    assert len(r['annual_metrics'])==2 and '71.6%' in str(r['annual_metrics'])
    assert {ref['id'] for ref in r['evidence']}=={'th','share'}


def test_frozen_annual_prompt_does_not_leak_previous_series_or_history(monkeypatch):
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    extra=record('th','泰国',SALES,'辆',**{'2023':89000,'2024':80400,'2025':138000,'2026':200000})
    extra['summary']='2023 年 89000 辆，2026 年 200000 辆'
    resp=dict(direct_answers=[dict(text='2025 年销量增长 71.6%',source_ids=['th'])],analogies=[],gaps=[])
    with patch('app.qa_service.model_json',return_value=resp) as model, patch('app.qa_service.retrieve',side_effect=AssertionError):
        result=ask('近两年市场规模和销量趋势如何？',[extra,*MIX[1:]],history=['2023年销量'],strategy='assisted')
    assert result['model_used']
    payload=model.call_args.args[0][1]['content']
    assert all(token not in payload for token in ['2023','2026','999999','89000'])
    assert {v['year'] for item in result['annual_metrics'] for v in item['measurement']['values']}=={2024,2025}


@pytest.mark.parametrize('claim',['2023 年销量 89,000 辆','出口签证需要核验','销量增长 71.6 个百分点','增长 99%','2024 年销量 138,000 辆'])
def test_inconsistent_model_claim_keeps_original_table(monkeypatch,claim):
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    resp=dict(direct_answers=[dict(text=claim,source_ids=['th'])],analogies=[],gaps=[])
    with patch('app.qa_service.model_json',return_value=resp) as model:
        r=ask('近两年市场规模和销量趋势如何？',strategy='assisted')
    assert model.call_count==1 and not r['model_used'] and r['model_attempted']
    assert '138,000' in r['answer'] and claim not in r['answer']


def test_entry_supplement_scoped_and_free():
    q='泰国纯电小型车市场机会如何？'
    r=ask(q)
    assert sum(bool(a.get('retail')) for a in r['direct_answers'])==2
    assert not any(a.get('retail') for a in ask(q,mode='strict')['direct_answers'])
    mixed=ask('泰国电动车市场规模、充电网络和MG4售价')
    assert '138,000' in mixed['answer'] and '11,900' in mixed['answer'] and '669,900' in mixed['answer']


@pytest.mark.parametrize('label',['新车销售占比','新车销售量占比','新车销量占比','新车占比','占新车销量的比例'])
def test_sales_share_aliases_keep_distinct_metrics(label):
    answer=ask(f'泰国电动乘用车市场2024至2025年的销量和{label}如何变化？这能否说明纯电整车进口机会在增加？')
    assert {e['id'] for e in answer['evidence']}=={'th','share'}
    assert '+71.6%' in answer['answer'] and '+10.00 个百分点' in answer['answer']
    only=ask('泰国2025年电动乘用车'+label)
    assert [e['id'] for e in only['evidence']]==['share']
    assert '23%' in only['answer']


@pytest.mark.parametrize('question',[
    '每卖出100辆新车，有几辆是电动车？','每卖出一百辆新车，电车有多少辆？',
    '每售出 100 台新车，其中有几台是电动汽车？','每百辆新车中有多少辆是电动汽车？',
    '100辆新车里有几辆是电动车？',
])
def test_new_vehicle_sample_uses_share_offline(question):
    r=ask('泰国2025年'+question)
    assert [s['id'] for s in r['evidence']]==['share']
    assert '23%' in r['answer'] and '每 100 辆新车中约有 23 辆' in r['answer']
    assert '138,000' not in r['answer']


def test_sample_requires_the_right_denominator_and_retains_separate_sales():
    assert not ask('每卖出100辆新车要交多少税？')['evidence']
    assert not ask('每百辆电动车中有几辆是纯电？')['evidence']
    assert [s['id'] for s in ask('泰国卖出多少辆电动车？')['evidence']]==['th']
    r=ask('泰国2025年电动车销量是多少？每卖出100辆新车，有几辆是电动车？')
    assert {s['id'] for s in r['evidence']}=={'share','th'}
    assert not ask('每卖出100辆新车，有几辆是电动车？',rows=[TH],strategy='assisted')['evidence']


@pytest.mark.parametrize('claim,accepted',[
    ('2025年每100辆新车中约有23辆电动乘用车，占比23%。',True),
    ('2025年每100辆新车有24辆是电动车。',False),
    ('2025年销量138,000辆。',False),
])
def test_sample_model_and_fallback_share_the_same_data(monkeypatch,claim,accepted):
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    resp=dict(direct_answers=[dict(text=claim,source_ids=['share'])],analogies=[],gaps=[])
    with patch('app.qa_service.model_json',return_value=resp) as model:
        r=ask('2025年泰国每卖出100辆新车，有几辆是电动车？',strategy='assisted')
    payload=json.loads(model.call_args.args[0][1]['content'])
    assert [s['id'] for s in payload['target_evidence']]==['share']
    assert r['model_used'] is accepted and '23%' in r['answer'] and '138,000' not in r['answer']
