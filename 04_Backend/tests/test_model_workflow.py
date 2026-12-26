import json
import sys
import httpx
import pytest

from app.qa_service import retrieve
from scripts import check_model_workflow as workflow


def test_isolated_workflow_is_offline_by_default(monkeypatch,capsys):
    monkeypatch.setattr(sys,'argv',['check_model_workflow.py'])
    monkeypatch.setattr(httpx,'post',lambda *a,**kw: pytest.fail('unexpected upstream request'))
    monkeypatch.setenv('DEEPSEEK_API_KEY','sensitive-test-value')
    assert workflow.main()==0
    raw = capsys.readouterr().out
    assert 'sensitive-test-value' not in raw and 'Demo123!' not in raw
    data = json.loads(raw)
    assert data['provider_requests']==0 and data['quality']=='unrated'
    assert data['sales_series_cited'] and data['business_text_changed']
    assert data['attempts']['qa']['retrieved_ids'][0]=='OWID-EV-THA-2025'
    assert set(data['reviews'])==set(workflow.CASES)


@pytest.mark.parametrize('missing',['DEEPSEEK_API_KEY','LLM_MODEL'])
def test_no_live_request_without_configuration(monkeypatch,missing):
    monkeypatch.setattr(sys,'argv',['check_model_workflow.py','--live','qa'])
    monkeypatch.delenv(missing,raising=False)
    monkeypatch.setattr(httpx,'post',lambda *a,**kw: pytest.fail('unexpected upstream request'))
    with pytest.raises(SystemExit) as exc:
        workflow.main()
    assert exc.value.code==2


def test_meter_refuses_retries_and_unapproved_cases():
    sent=[]
    def send(url,**kwargs):
        sent.append(kwargs['json']['max_tokens'])
        return httpx.Response(200,json={'usage':{'total_tokens':123},'choices':[{'finish_reason':'length'}]})
    meter=workflow.Meter(['decision'],True,send)
    meter.current='decision'
    body={'messages':[{'content':json.dumps({'target_evidence':[{'id':'T'}]})}]}
    call=lambda: meter.post(workflow.ENDPOINT+'/chat/completions',json=body)
    call()
    with pytest.raises(RuntimeError,match='REQUEST_LIMIT'):
        call()
    meter.current='qa'
    with pytest.raises(RuntimeError,match='REQUEST_LIMIT'):
        call()
    assert sent==[1500] and meter.entries['decision']['usage']['total_tokens']==123


def test_sales_ranking_keeps_years_and_review_scope():
    def row(sid,year,unit='辆',status='待人工复核'):
        return dict(id=sid,industry='新能源汽车',country='泰国',title='电动乘用车销量',reviewStatus=status,
                    observations=[dict(metric='电动乘用车销量',unit=unit,basis='统计值',period=year,value=1)])
    rows=[row('A','2025','万辆'),row('B','2024'),row('C','2025')]
    first=lambda q: retrieve(q,'泰国','新能源汽车',rows)[0][0]['id']
    assert first('2025 年销量')=='C'
    assert first('2024 年销量')=='B'
    assert first('2025 年销量占比')=='A'
    rows[0]['reviewStatus']='已人工复核'
    assert first('2025 年销量')=='A'
