from app import statistics_agent as agent
from test_academic import client
import json
import httpx


def test_dual(monkeypatch):
    c=client()
    def sync():
        return c.post('/api/decision/statistics/0/verify',json=dict(countries=['柬埔寨','越南'],industry='新能源汽车'))
    monkeypatch.setenv('LLM_ENABLED','1')
    monkeypatch.setenv('DEEPSEEK_API_KEY','test')
    monkeypatch.delenv('QWEN_API_KEY',raising=False)
    monkeypatch.delenv('DASHSCOPE_API_KEY',raising=False)
    assert sync().status_code==503
    monkeypatch.setenv('DASHSCOPE_API_KEY','test')
    monkeypatch.setattr(agent,'download',lambda k:"Entity,Code,Year,Electric cars sold\nCambodia,KHM,2011,4\nVietnam,VNM,2011,5")
    def post(url,**kw):
        votes={code:{"pass":code=="KHM" or "enable_thinking" not in kw["json"],"reason":"核对"} for code in ["KHM","VNM"]}
        return httpx.Response(200,request=httpx.Request("POST",url),json={"choices":[{"finish_reason":"stop","message":{"content":json.dumps(votes)}}]})
    monkeypatch.setattr(agent.httpx,"post",post)
    r=sync().json()
    assert r["added"]==1 and r["ids"][0].startswith("STAT-KHM")
    assert len(r["checks"])==2 and sync().json()["added"]==0
    def fail(*args,**kw):
        raise httpx.ReadTimeout("timeout")
    monkeypatch.setattr(agent.httpx,"post",fail)
    assert all(not a["accepted"] for a in sync().json()["checks"])
