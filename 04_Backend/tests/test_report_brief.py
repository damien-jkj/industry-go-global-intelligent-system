import json
from test_academic import client
from app import qa_service
from app.trade_research import snapshot

def test_brief(monkeypatch):
    c=client('enterprise')
    path='/api/decision/notebooks/brief'
    note=dict(plan={},version=snapshot()[0],focus='优先增长')
    monkeypatch.setenv('LLM_BASE_URL','https://api.deepseek.com')
    monkeypatch.setattr(qa_service,'model_status',lambda:dict(enabled=False,key_configured=False))
    assert c.post(path,json=note).status_code==503
    monkeypatch.setattr(qa_service,'model_status',lambda:dict(enabled=True,key_configured=True,model='test'))
    part=dict(text='建议先核查渠道的实际交付能力。')
    def fake(messages,thinking,receipt):
        payload=json.loads(messages[1]['content'])
        assert thinking and set(payload)=={'year','markets','focus'}
        part.setdefault('codes',[next(iter(payload['markets']))])
        return dict.fromkeys(['decision','tradeoff','action'],part)
    monkeypatch.setattr(qa_service,'model_json',fake)
    assert c.post(path,json={**note,'body':'private'}).status_code==422
    assert c.post(path,json={**note,'version':'0'*64}).status_code==409
    assert c.post(path,json=note).json()['sections'][0]['evidence']
    part['codes']=['BAD']
    assert c.post(path,json=note).status_code==502
    monkeypatch.setenv('LLM_BASE_URL','https://example.com')
    assert c.post(path,json=note).status_code==503
