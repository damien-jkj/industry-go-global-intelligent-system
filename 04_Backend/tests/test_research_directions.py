import json
from fastapi.testclient import TestClient
from sqlalchemy import select,update
from app.main import app
from app import academic_service as svc
from app.database import engine,academic_configs
from app.qa_service import retrieve
from test_academic import client,paper,settings


def test_direction_catalogue_and_configuration_validation():
    c=client();catalogue=c.get('/api/academic/providers').json()
    assert len(catalogue['research_directions'])==7
    assert '市场趋势与预测' in catalogue['research_directions'] and '新能源汽车' in catalogue['industries']
    assert c.put('/api/academic/providers/crossref/config',json={'search':settings(research_directions=[])}).status_code==422
    assert c.put('/api/academic/providers/crossref/config',json={'search':settings(keywords='x'*121)}).status_code==422
    body=settings(industries=['新能源汽车'],research_directions=['市场趋势与预测'],keywords='demand forecasting')
    assert c.put('/api/academic/providers/crossref/config',json={'search':body}).status_code==200
    query=svc.search_queries(svc.config('crossref'))[0][3]
    assert 'market trends forecasting' in query and 'demand forecasting' in query
    assert 'e-commerce' not in query and 'electric vehicle' in query


def test_directions_are_used_in_actual_queries_and_published_metadata(monkeypatch):
    c=client();queries=[];item=paper(3000)
    item['title']='Thailand electric vehicle market growth and forecasting research'
    item['abstract']='Thailand electric vehicle market demand and forecasting trends based on economic growth data. '*8
    def search(provider,query,params,page):queries.append(query);return [item],True
    monkeypatch.setattr(svc,'request_page',search);monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    svc.save_config('crossref',settings(industries=['新能源汽车'],research_directions=['市场规模与增长','市场趋势与预测'],keywords='retail',auto_review=False))
    result=svc.run_job(svc.create_job('crossref','admin'))
    assert any('market growth retail' in q for q in queries)
    assert any('market trends forecasting retail' in q for q in queries)
    assert result['counts']['added']==1 and result['counts']['duplicates']==1
    candidate=c.get('/api/academic/candidates').json()['items'][0]
    assert candidate['record']['industries']==['新能源汽车']
    assert candidate['record']['research']['researchDirections']==['市场规模与增长','市场趋势与预测']
    payload={'action':'publish','title':item['title'],'country':'泰国','industry':'新能源汽车','published':'2025','summary':'Reviewed general market study','period':'Study period unknown','scope':'General economic context, not product statistics','confirmed':True}
    response=c.post('/api/discovery/candidates/'+candidate['url_key']+'/decision',json=payload)
    assert response.status_code==200
    stored=c.get('/api/sources/'+response.json()['source_id']).json()
    direct,reference=retrieve('市场趋势','泰国','跨境电商',[stored])
    assert not direct and not reference
    assert retrieve('市场趋势','泰国','新能源汽车',[stored])[0][0]['id']==stored['id']


def test_market_scope_rejects_unrelated_forecasts(monkeypatch):
    c=client();item=paper(3001);item['title']='Thailand monsoon rainfall forecasting';item['abstract']='Thailand rainfall forecasting and weather trends. '*8
    monkeypatch.setattr(svc,'request_page',lambda *args:([item],True));monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    svc.save_config('crossref',settings(industries=['新能源汽车'],research_directions=['市场趋势与预测'],auto_review=False))
    result=svc.run_job(svc.create_job('crossref','admin'))
    assert result['counts']['added']==0 and result['counts']['irrelevant']==1


def test_query_budget_rotation_and_changed_direction_reset(monkeypatch):
    client();queries=[]
    monkeypatch.setattr(svc,'request_page',lambda provider,q,*args:(queries.append(q) or [],False));monkeypatch.setattr(svc.time,'sleep',lambda _:None)
    params={**svc.DEFAULT,'research_directions':list(svc.DIRECTIONS),'auto_review':False}
    svc.save_config('crossref',params);svc.run_job(svc.create_job('crossref','admin'))
    assert len(queries)==18
    first=queries[0];queries.clear();svc.run_job(svc.create_job('crossref','admin'))
    assert queries[0]!=first
    svc.save_config('crossref',{**params,'research_directions':['市场趋势与预测']})
    with engine().connect() as c:paging=c.execute(select(academic_configs.c.paging).where(academic_configs.c.provider=='crossref')).scalar_one()
    assert json.loads(paging)=={}


def test_legacy_config_gets_new_direction_defaults():
    client();svc.save_config('crossref',settings())
    old={k:v for k,v in settings().items() if k not in ['research_directions','keywords']}
    with engine().begin() as c:c.execute(update(academic_configs).where(academic_configs.c.provider=='crossref').values(body=json.dumps(old)))
    updated=svc.config('crossref')
    assert updated['research_directions']==svc.DEFAULT_DIRECTIONS and updated['keywords']==''
