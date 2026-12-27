import json
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from app.database import engine,sources,revisions
from app.qa_service import retrieve,answer_question
from test_academic import client
from test_qa_comparison import enable

KIND='学术研究与行业调查'

@pytest.fixture
def records():
    # Synthetic surveys test provenance boundaries, not real-world EV findings.
    c=client();data=[]
    for key,country in [('TEST-TH','泰国'),('TEST-REGION','区域研究')]:
        row={'id':key,'country':country,'industry':'新能源汽车','kind':KIND,
             'title':'Synthetic electric vehicle consumer survey','summary':'消费者购买偏好研究',
             'publisher':'Synthetic test publisher','published':'2025','period':'2024',
             'scope':'Test sample only','url':'https://example.invalid/'+key,'curation':'ai',
             'reviewStatus':'待人工复核','research':{'studyPeriod':'2024','sampleRegion':country,
             'population':'Synthetic vehicle buyers','method':'Synthetic questionnaire',
             'limitations':'Test sample only','access':'abstract_only','dataset':'synthetic',
             'sampleSize':100,'abstract':'Synthetic electric vehicle consumer survey. '*8}}
        if country=='区域研究':row['applicableCountries']=['泰国','新加坡']
        data.append(row)
    with engine().begin() as con:
        for row in data:
            payload=json.dumps(row,ensure_ascii=False)
            con.execute(sources.insert().values(id=row['id'],version=1,body=payload))
            con.execute(revisions.insert().values(id=row['id'],version=1,body=payload,actor='test',created=1))
    return data

def test_research_classification_provenance_and_regional_filter(records):
    c=client();rows=c.get('/api/sources',params={'kind':KIND}).json()['items']
    assert len(rows)==2 and all(r['research']['sampleSize']==100 for r in rows)
    assert c.get('/api/sources',params={'country':'新加坡','kind':KIND}).json()['total']==1
    assert c.get('/api/sources',params={'country':'France','kind':KIND}).json()['total']==0

def test_regional_research_is_not_target_country_evidence_or_current_law(records):
    direct,comparison=retrieve('消费者研究','泰国','新能源汽车',records)
    assert [r['id'] for r in direct]==['TEST-TH']
    assert [r['id'] for r in comparison]==['TEST-REGION']
    assert retrieve('进口关税是多少','泰国','新能源汽车',records)==([],[])

def test_qa_rejects_regional_citation_as_domestic(monkeypatch,records):
    enable(monkeypatch,{'direct_answers':[{'text':'Unsupported transfer','source_ids':['TEST-REGION']}],'analogies':[],'gaps':[]})
    with pytest.raises(HTTPException) as exc:
        answer_question(SimpleNamespace(country='泰国',industry='新能源汽车',question='消费者研究'),records)
    assert exc.value.status_code==502

def test_review_preserves_metadata_and_compliance_excludes_research(records):
    c=client();item=records[0]
    response=c.put('/api/sources/'+item['id'],json={'expected_version':1,'summary':'Reviewed test sample only','reviewStatus':'已人工复核'})
    assert response.status_code==200 and response.json()['research']==item['research']
    evidence=c.post('/api/compliance/screen',json={'country':'泰国','industry':'新能源汽车','product':'electric vehicle'}).json()['evidence']
    assert all(r['kind']!=KIND for r in evidence)
