from unittest.mock import patch
import pytest
from app import semantic
from app.routes import Question
from app.qa_tools import quick_answer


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
