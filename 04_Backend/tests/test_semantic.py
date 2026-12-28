import json
from unittest.mock import patch
import pytest
from app import semantic
from app.routes import Question
from app.qa_tools import assist, quick_answer


def record(sid,country='泰国',status='已人工复核'):
    return dict(id=sid,industry='新能源汽车',country=country,title='本地渠道指引',summary='应考虑当地消费者的售后需要',
                kind='业务指引',url='https://example.org',reviewStatus=status)


def test_semantic_separate_and_scoped(monkeypatch):
    body=Question(country='泰国',industry='新能源汽车',review_mode='strict',question='怎样照顾客户体验',
                  strategy='lookup',semantic=True)
    rows=[record('a'),record('b','印度尼西亚'),record('c',status='待人工复核'),
          dict(record('d'),applicableCountries=['印度尼西亚'])]
    monkeypatch.setattr(semantic,'installed',lambda:True)
    with patch.object(semantic,'candidates',side_effect=lambda q,items:items) as match:
        result=quick_answer(body,rows)
        assert [r['id'] for r in match.call_args.args[1]]==['a']
        assert [r['id'] for r in result['related']]==['a']
        assert not result['direct_answers'] and not result['evidence']
        quick_answer(body.model_copy(update={'semantic':False}),rows)
        assert match.call_count==1


def test_missing_files_or_inference_error_preserves_answers(monkeypatch):
    q=Question(country='泰国',industry='新能源汽车',question='寻找渠道商',semantic=True)
    rows=[record('a')]
    expected=quick_answer(q.model_copy(update={'semantic':False}),rows)
    for present in (False,True):
        monkeypatch.setattr(semantic,'installed',lambda:present)
        with patch.object(semantic,'encoder',side_effect=RuntimeError('private')):
            result=quick_answer(q,rows)
        assert result['query_preprocessing']['semantic_status']=='unavailable'
        assert result['answer']==expected['answer'] and not result['related']


def test_fusion_cannot_promote_low_score_or_unknown_code():
    assert semantic.fuse('汽车售后',['汽车售后','维修'],[0.1,0.8])==[1]
    assert semantic.candidates('HS 123456',[record('x')])==[]


@pytest.mark.skipif(not semantic.installed(),reason='optional local model not installed')
def test_actual_embedding_and_incremental_cache():
    model=semantic.encoder()
    with patch.object(model,'encode',wraps=model.encode) as calls:
        model.scores('问题一',['年度报告样本一','用于测试的第二份'])
        calls.reset_mock()
        model.scores('问题二',['年度报告样本一','修改后的第二份'])
        assert [arg.args[0] for arg in calls.call_args_list]==[['修改后的第二份'],['问题二']]
        assert model.encode(['向量维度']).shape==(1,384)


def test_matched_source_not_repeated_as_further_reading(monkeypatch):
    q=Question(country='泰国',industry='新能源汽车',question='寻找渠道商',semantic=True)
    monkeypatch.setattr(semantic,'installed',lambda:True)
    with patch.object(semantic,'candidates',side_effect=lambda q,items:items):
        result=quick_answer(q,[record('a')])
    assert result['evidence'][0]['id']=='a'
    assert result['related']==[]


def test_cross_market_and_exact_code_do_not_invoke_encoder(monkeypatch):
    monkeypatch.setattr(semantic,'installed',lambda:True)
    with patch.object(semantic,'encoder') as enc:
        for text in ('泰国和印尼渠道对比','HS 87038098','二手摩托车'):
            q=Question(country='泰国',industry='新能源汽车',question=text,semantic=True)
            assert not quick_answer(q,[record('a')])['related']
        enc.assert_not_called()


def test_exact_hs_suffix_is_not_inferred_from_broader_code():
    q=Question(country='泰国',industry='新能源汽车',question='HS 8703.80.98 进口关税是多少',semantic=True)
    rows=[dict(record('a'),summary='税则列出 870380 和 87038097 进口关税')]
    assert not quick_answer(q,rows)['evidence']
    rows.append(dict(record('b'),summary='税则列出 87038098'))
    result=quick_answer(q,rows)
    assert [r['id'] for r in result['evidence']]==['b'] and not result['related']


def test_share_intent_needs_an_unambiguous_margin(monkeypatch):
    monkeypatch.setattr(semantic,'installed',lambda:True)
    question='新车里面电车多不多？'
    with patch.object(semantic,'encoder') as get:
        get.return_value.scores.return_value=[0.8,0.75,0.78,0.79,0.6,0.5,0.6]
        assert not semantic.suggests_sales_share(question)
        get.return_value.scores.return_value=[0.8,0.75,0.78,0.7,0.6,0.5,0.6]
        assert semantic.suggests_sales_share(question)
        assert not semantic.suggests_sales_share('泰国新车里电动车故障率高吗？')
        get.return_value.scores.side_effect=RuntimeError()
        assert not semantic.suggests_sales_share(question)


POLICY_QUESTION=Question(country='泰国',industry='新能源汽车',question='电池大小影响购车补助金额吗',
                         review_mode='explore',strategy='assisted',semantic=True)
ANNOUNCEMENT=dict(record('update'),kind='政策公告',title='EV3.5 补贴激励后续调整',
                  summary='补贴拨付与本地生产计划有关。')
SCHEDULE=dict(record('table',status='待人工复核'),kind='政策公告',title='按电池容量划分的补贴原表',
              summary='至少 50 kWh 补贴 50,000 泰铢；10 至小于 50 kWh 补贴 25,000 泰铢。')


@pytest.fixture
def hybrid(monkeypatch):
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    monkeypatch.setattr(semantic,'installed',lambda:True)
    monkeypatch.setattr(semantic,'candidates',lambda q,items:items)
    return [ANNOUNCEMENT,SCHEDULE,record('other'),
            dict(SCHEDULE,id='research',kind='学术研究与行业调查',research={'type':'摘要'}),
            dict(SCHEDULE,id='abroad',country='印度尼西亚'),
            dict(SCHEDULE,id='wrong-scope',applicableCountries=['印度尼西亚'])]


def test_semantic_policy_evidence_only_when_scoped_relevant_and_cited(hybrid):
    response=dict(direct_answers=[dict(text='10 kWh 至低于 50 kWh 为 2.5 万泰铢。',source_ids=['table'])],
                  analogies=[],gaps=[])
    with patch('app.qa_service.model_json',return_value=response) as model:
        result=assist(POLICY_QUESTION,hybrid)
    payload=json.loads(model.call_args.args[0][1]['content'])
    assert [s['id'] for s in payload['target_evidence']]==['update','table']
    assert payload['semantic_source_ids']==['table'] and result['model_used']
    assert [s['id'] for s in result['evidence']]==['update','table']
    assert result['unreviewed_source_ids']==['table']
    assert {s['id'] for s in result['related']}=={'other','research'}
    assert result['query_preprocessing']['retrieval_steps'][-1]['stage']=='语义补查'


@pytest.mark.parametrize('source,claim,accepted',[
    ('update','补贴拨付与本地生产计划有关。',True),
    ('other','引用了主题不匹配的资料。',False),
    ('update','每辆 50,000 泰铢。',False),
    ('table','按 50 kWh 发放 75,000 泰铢。',False),
])
def test_uncited_or_invalid_supplement_remains_further_reading(hybrid,source,claim,accepted):
    response=dict(direct_answers=[dict(text=claim,source_ids=[source])],analogies=[],gaps=[])
    with patch('app.qa_service.model_json',return_value=response):
        result=assist(POLICY_QUESTION,hybrid)
    assert result['model_used'] is accepted
    assert [s['id'] for s in result['evidence']]==['update']
    assert 'table' in [s['id'] for s in result['related']]
    assert not result['unreviewed_source_ids']


@pytest.mark.parametrize('settings',[dict(semantic=False),dict(review_mode='strict'),
                                     dict(review_mode='standard'),dict(include_pending=False)])
def test_model_cannot_cite_out_of_scope_vector_record(hybrid,settings):
    response=dict(direct_answers=[dict(text='每辆 50,000 泰铢。',source_ids=['table'])],analogies=[],gaps=[])
    with patch('app.qa_service.model_json',return_value=response) as model:
        result=assist(POLICY_QUESTION.model_copy(update=settings),hybrid)
    payload=json.loads(model.call_args.args[0][1]['content'])
    assert [s['id'] for s in payload['target_evidence']]==['update']
    assert not result['model_used'] and '50,000' not in result['answer']


def test_semantic_search_cannot_bypass_product_or_hs_constraints(hybrid):
    with patch('app.qa_service.model_json',side_effect=AssertionError):
        for q in ('二手车补助金额','HS 8703.80.98 的补贴条件'):
            result=assist(POLICY_QUESTION.model_copy(update=dict(question=q)),hybrid)
            assert not result['evidence']
