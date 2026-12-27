import json
from pathlib import Path
from unittest.mock import patch

import httpx
import pytest
from fastapi import HTTPException

from app.qa_service import model_json
from app.qa_tools import assist
from app.routes import Question

ROWS=json.loads((Path(__file__).parents[1]/'data/sources.json').read_text(encoding='utf-8-sig'))
QUESTION=Question(country='泰国',question='泰国市场机会如何？',industry='新能源汽车',
                  review_mode='standard',strategy='assisted',planning=True)


@pytest.mark.parametrize('tools',[['retail','retail'],['channels','../../bad'],['retail']*3,
                                  [{'market':'印尼'}],HTTPException(504)])
def test_planning_budget_and_scope(monkeypatch,tools):
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    first=tools if isinstance(tools,HTTPException) else {'tools':tools,'_usage':{'total_tokens':8}}
    second=dict(direct_answers=[dict(text='销量上升',source_ids=['OWID-EV-THA-2025'])],
                analogies=[],gaps=[],tips=[],_usage={'total_tokens':100})
    with patch('app.qa_service.model_json',side_effect=[first,second]) as m:
        result=assist(QUESTION,ROWS)
    assert m.call_count==2 and m.call_args_list[0].kwargs['planning']
    assert result['model_used'] and all(r['country']=='泰国' for r in result['evidence'])
    assert len(result['evidence'])<=5
    plan=result['query_preprocessing']['plan']
    if tools==['retail','retail']:
        assert plan['added']==['在售车型公开售价']
        assert result['model_usage']['total_tokens']==108
    else:
        assert not plan['selected'] and plan['status']=='failed'


@pytest.mark.parametrize('change',[dict(strategy='lookup'),dict(review_mode='strict'),dict(planning=False),
                                   dict(question='2025年销量'),dict(question='泰国和印尼哪个更适合出海？')])
def test_no_extra_planning(monkeypatch,change):
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    with patch('app.qa_service.model_json',return_value=dict(direct_answers=[],analogies=[],gaps=[])) as m:
        assist(QUESTION.model_copy(update=change),ROWS)
    assert m.call_count<=1 and not any(c.kwargs.get('planning') for c in m.call_args_list)


@pytest.mark.parametrize('profile,expected,thinking',[('pro','deepseek-v4-pro','enabled'),('thinking','deepseek-flash','enabled'),('bad','deepseek-flash','disabled')])
def test_qa_profiles(monkeypatch,profile,expected,thinking):
    monkeypatch.setenv('QA_PROFILE',profile)
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    response=httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),
                           json={'choices':[{'message':{'content':'{}'}}]})
    with patch('app.qa_service.httpx.post',return_value=response) as post:
        model_json([],chat_only=True)
        payload=post.call_args.kwargs['json']
        assert (payload['model'],payload['thinking']['type'])==(expected,thinking)
        model_json([],chat_only=True,planning=True)
        assert post.call_args.kwargs['json']['max_tokens']==220


def test_year_comparison_and_context(monkeypatch):
    monkeypatch.setenv('QA_DEEPSEEK_API_KEY','synthetic')
    response=dict(direct_answers=[dict(text='2025年泰国电动乘用车销量138,000辆，较2024年80,400辆同比+71.6%。',
                                      source_ids=['OWID-EV-THA-2025'])],analogies=[],gaps=[],tips=[])
    with patch('app.qa_service.model_json',return_value=response):
        result=assist(QUESTION.model_copy(update={'question':'近两年市场规模和销量趋势如何？'}),ROWS)
    assert result['model_used']
    result=assist(QUESTION.model_copy(update={'question':'泰国市场机会如何？请结合渠道和充电条件给出进入建议。','strategy':'lookup'}),ROWS)
    assert '138,000' in result['answer']
