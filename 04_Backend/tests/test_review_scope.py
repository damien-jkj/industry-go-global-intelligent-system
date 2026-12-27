import json
from unittest.mock import patch

from sqlalchemy import insert
from test_auth_versions import session
from app.database import engine, sources
from app.statistics_agent import save


def test_review_audit_filter_and_rule_ingest():
    c = session("analyst")
    row = c.get("/api/sources/IEA-2026-TH").json()
    path = "/api/sources/" + row["id"]
    payload = dict(summary=row["summary"], expected_version=1, reviewStatus="已人工复核")
    assert c.put(path, json={**payload, "reviewStatus":"AI审核通过"}).status_code == 422
    saved = c.put(path, json=payload).raise_for_status().json()
    assert saved["reviewedAt"].endswith("+00:00") and saved["curation"] == row["curation"]
    assert c.put(path, json=payload).status_code == 409
    filtered = c.get("/api/sources", params={"review_status":"已人工复核"}).json()
    assert filtered["total"] == 1 and filtered["items"][0]["id"] == row["id"]
    reset = c.put(path, json={**payload,"expected_version":2,"reviewStatus":"待人工复核"}).json()
    assert reset["reviewedAt"] is None
    versions = c.get(path + "/versions").json()["items"]
    assert len(versions) == 3 and versions[1]["actor"] == "analyst"
    assert versions[1]["record"]["reviewedAt"] == saved["reviewedAt"]
    assert c.get("/api/sources?review_status=invalid").status_code == 422
    save(0, {("KHM","2010"): 1}, ["柬埔寨"], "test")
    stats = c.get("/api/sources?curation=rule").json()
    assert stats["total"] == 1 and stats["items"][0]["reviewStatus"] == "待人工复核"


def test_scan_and_question_use_same_human_only_scope(monkeypatch):
    c = session("enterprise")
    industry = "新能源汽车"
    target = "泰国"
    question = dict(country=target, industry=industry, question="samplemarket", include_pending=False)
    with patch('app.qa_service.general_analysis') as fallback:
        response = c.post("/api/qa", json=question)
        assert response.status_code == 422 and response.json()["detail"]["code"] == "NO_REVIEWED_EVIDENCE"
        fallback.assert_not_called()
    with engine().begin() as conn:
        for i, status in enumerate(["待人工复核","AI审核通过","已人工复核"]):
            key=f"sample-{i}"
            r=dict(id=key, title="samplemarket", summary="samplemarket", scope="sample", country=target,
                   kind="市场数据", industry=industry, curation="ai", reviewStatus=status,
                   reviewedAt="2026-01-01", publisher="test", url="https://example.org",
                   observations=[dict(metric="电动乘用车销量",period="2025",unit="辆",value=10,basis="统计值")])
            conn.execute(insert(sources).values(id=key,version=1,body=json.dumps(r)))
    assert c.get("/api/sources",params={"review_status":"AI审核通过"}).json()["total"] == 1
    for pending, expected in [(True,{"sample-0","sample-1","sample-2"}),(False,{"sample-2"})]:
        scan = c.post("/api/decision/scan", json=dict(countries=[target], industry=industry,
                      include_pending=pending)).raise_for_status().json()
        cards = {k:v for k,v in scan["sources"].items() if k.startswith("sample-")}
        assert set(cards) == expected
        assert {k for k,v in cards.items() if v.get("reviewedAt")} == {"sample-2"}
        from app import qa_service
        with patch.object(qa_service,"retrieve",wraps=qa_service.retrieve) as search:
            monkeypatch.setenv("LLM_ENABLED","0")
            assert c.post("/api/qa",json={**question,"include_pending":pending}).status_code == 503
            assert {r["id"] for r in search.call_args.args[-1] if r["id"].startswith("sample-")} == expected
