import json,threading
import httpx,pytest
from fastapi import HTTPException
from app import qa_service as qa


def configure(monkeypatch):
    monkeypatch.setenv('LLM_ENABLED','1');monkeypatch.setenv('DEEPSEEK_API_KEY','synthetic-private-key')


@pytest.mark.parametrize('status,code',[(401,'MODEL_AUTH_FAILED'),(403,'MODEL_AUTH_FAILED'),(429,'MODEL_RATE_LIMITED'),(404,'MODEL_CONFIG_INVALID'),(500,'MODEL_UPSTREAM_ERROR')])
def test_upstream_failure_has_actionable_code_without_leaking_body(monkeypatch,caplog,status,code):
    configure(monkeypatch)
    monkeypatch.setattr(qa.httpx,'post',lambda *a,**kw:httpx.Response(status,request=httpx.Request('POST','https://test.invalid'),text='synthetic-private-key upstream detail'))
    with pytest.raises(HTTPException) as exc:qa.model_json([])
    assert exc.value.detail['code']==code and exc.value.detail['request_id']
    assert 'synthetic-private-key' not in caplog.text+str(exc.value.detail)


def test_request_reset_is_not_reported_as_citation_failure(monkeypatch):
    configure(monkeypatch)
    def reset(*a,**kw):raise httpx.RemoteProtocolError('connection reset')
    monkeypatch.setattr(qa.httpx,'post',reset)
    with pytest.raises(HTTPException) as exc:qa.model_json([])
    assert exc.value.detail['code']=='MODEL_CONNECTION_FAILED'


def test_total_timeout_does_not_wait_for_blocked_model(monkeypatch):
    configure(monkeypatch);release=threading.Event();finished=threading.Event()
    monkeypatch.setattr(qa,'QA_DEADLINE',.03)
    def blocked(*a,**kw):
        release.wait(3);finished.set()
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),json={'choices':[{'message':{'content':'{}'}}]})
    monkeypatch.setattr(qa.httpx,'post',blocked)
    try:
        with pytest.raises(HTTPException) as exc:qa.model_json([])
        assert exc.value.status_code==504 and exc.value.detail['code']=='MODEL_TIMEOUT'
        assert not finished.is_set()
    finally:release.set();finished.wait(2)


def test_truncated_output_has_distinct_failure(monkeypatch):
    configure(monkeypatch)
    monkeypatch.setattr(qa.httpx,'post',lambda *a,**kw:httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),json={'choices':[{'finish_reason':'length','message':{'content':'{'}}]}))
    with pytest.raises(HTTPException) as exc:qa.model_json([])
    assert exc.value.detail['code']=='MODEL_OUTPUT_TRUNCATED'


def test_compact_evidence_preserves_provenance_and_sample_boundaries():
    record={'id':'sample','country':'A','summary':'s'*9000,'reviewStatus':'pending','aiReview':{'huge':'x'*100000},'research':{'abstract':'a'*20000,'sampleSize':2028,'studyPeriod':'2023-07','limitations':'local sample only','access':'abstract only','doi':'10.1/test','authors':['A']}}
    result=qa.model_record(record)
    assert 'aiReview' not in result
    assert result['research']['sampleSize']==2028 and result['research']['limitations']=='local sample only'
    assert result['research']['studyPeriod']=='2023-07' and result['research']['access']=='abstract only'
    assert len(json.dumps(result))<12000



def test_truncation_retries_once_with_complete_fresh_response(monkeypatch):
    configure(monkeypatch);monkeypatch.setenv('LLM_MODEL','deepseek-flash');calls=[]
    messages=[{'role':'system','content':'Return JSON'},{'role':'user','content':'evidence source-1'}]
    def respond(*args,**kwargs):
        calls.append(kwargs['json'])
        choice={'finish_reason':'length','message':{'content':'{"broken":'}} if len(calls)==1 else {'finish_reason':'stop','message':{'content':'{"ok":true}'}}
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),json={'choices':[choice]})
    monkeypatch.setattr(qa.httpx,'post',respond)
    assert qa.model_json(messages)=={'ok':True}
    assert len(calls)==2
    assert calls[0]['thinking']=={'type':'disabled'} and calls[0]['max_tokens']==8192
    assert calls[1]['max_tokens']==12288 and calls[1]['messages'][:2]==messages
    assert 'broken' not in json.dumps(calls[1]['messages'])


def test_repeated_truncation_is_bounded_to_two_calls(monkeypatch):
    configure(monkeypatch);calls=[]
    def respond(*args,**kwargs):
        calls.append(1)
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),json={'choices':[{'finish_reason':'length','message':{'content':'{'}}]})
    monkeypatch.setattr(qa.httpx,'post',respond)
    with pytest.raises(HTTPException) as exc:qa.model_json([])
    assert exc.value.detail['code']=='MODEL_OUTPUT_TRUNCATED' and len(calls)==2


def test_non_deepseek_provider_receives_no_thinking_extension(monkeypatch):
    configure(monkeypatch);monkeypatch.setenv('LLM_MODEL','another-model')
    def respond(*args,**kwargs):
        assert 'thinking' not in kwargs['json']
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),json={'choices':[{'message':{'content':'{}'}}]})
    monkeypatch.setattr(qa.httpx,'post',respond)
    assert qa.model_json([])=={}


def test_no_retry_when_total_budget_is_nearly_used(monkeypatch):
    configure(monkeypatch);monkeypatch.setattr(qa,'QA_DEADLINE',10);calls=[]
    def respond(*args,**kwargs):
        calls.append(1)
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),json={'choices':[{'finish_reason':'length','message':{'content':'{'}}]})
    monkeypatch.setattr(qa.httpx,'post',respond)
    with pytest.raises(HTTPException):qa.model_json([])
    assert len(calls)==1


def test_duplicate_response_fields_are_not_silently_overwritten(monkeypatch):
    configure(monkeypatch)
    def post(*a, **kw):
        return httpx.Response(200,request=httpx.Request('POST','https://test.invalid'),
            json={'choices':[{'message':{'content':'{"summary":{"ref":"M1","ref":"P1"}}'}}]})
    monkeypatch.setattr(qa.httpx,'post',post)
    with pytest.raises(HTTPException) as exc:
        qa.model_json([])
    assert exc.value.detail['code']=='MODEL_RESPONSE_INVALID'
