import json,hashlib
import httpx,pytest
from sqlalchemy import select
from app import academic_service as academic,academic_extra as extra,discovery_service as discovery
from app.refresh_service import valid_url
from app.database import engine,discoveries
from test_academic import client,prepare,settings,paper

def test_catalogue_provenance_manual_only_and_permissions():
    c=client();feeds=c.get('/api/discovery/feeds').json()['items']
    assert len(feeds)==24 and len({f['id'] for f in feeds})==24
    assert {'政府部门','行业协会','研究机构','国际组织'}=={f['category'] for f in feeds}
    boi=next(f for f in feeds if f['id']=='discovery:boi-th')
    assert boi['access_mode']=='manual'
    result=c.post('/api/discovery/scan',json={'feed_id':boi['id'],'use_ai':False}).json()
    assert result['status']=='manual_only'
    assert c.put('/api/discovery/feeds/'+boi['id']+'/schedule',json={'enabled':True,'interval_hours':24}).status_code==422
    assert client('enterprise').get('/api/academic/providers').status_code==403

def test_new_listing_sources_handle_read_more_and_sort_recent_links():
    mida=next(f for f in discovery.FEEDS if f['id']=='discovery:mida-releases')
    html='<a href="/media-release/electric-vehicle-manufacturing/">Read More</a><a href="https://evil.test/media-release/electric-vehicle/">EV sales report</a>'
    rows=discovery.listing_links(html,mida['url'],mida)
    assert len(rows)==1 and 'electric vehicle manufacturing' in rows[0][1]
    lta=next(f for f in discovery.FEEDS if f['id']=='discovery:lta-news')
    html='<a href="/content/ltagov/en/newsroom/2025/1/ev-from-2027.html">Electric vehicles from 2027</a><a href="/content/ltagov/en/newsroom/2026/9/ev.html">EV charging update</a>'
    rows=discovery.listing_links(html,lta['url'],lta)
    assert '/2026/9/' in rows[0][0]  # Title forecast year must not override URL publication-year hint.
    assert discovery.classify('Automotive industry','General vehicle market statistics',mida)[1]==[]

def mock_transport(monkeypatch,handler):
    original=httpx.Client
    monkeypatch.setattr(extra.httpx,'Client',lambda **kw:original(transport=httpx.MockTransport(handler),**kw))

def test_semantic_adapter_key_paging_dates_and_missing_abstract(monkeypatch):
    monkeypatch.setenv('SEMANTIC_SCHOLAR_API_KEY','synthetic-key')
    def handler(request):
        assert request.url.host=='api.semanticscholar.org' and request.headers['x-api-key']=='synthetic-key'
        assert request.url.params['offset']=='50' and request.url.params['year']=='2020-2026'
        return httpx.Response(200,json={'data':[{'paperId':'a'*40,'title':'Thailand electric vehicle market study','abstract':'Thai electric vehicle consumer survey. '*10,'year':2025,'authors':[{'name':'Test Author'}],'externalIds':{'DOI':'10.1234/EV'}},{'paperId':'b'*40,'title':'Future electric vehicle study','year':2030},{'paperId':'c'*40,'title':'Metadata only electric vehicle study','year':2025}],'next':None})
    mock_transport(monkeypatch,handler)
    rows,ended=academic.request_page('semanticscholar','Thai electric vehicle',settings(until_year=2026),1)
    assert ended and len(rows)==1 and rows[0]['doi']=='10.1234/ev'
    assert rows[0]['publisher']=='未载明'

def test_semantic_rate_limit_is_not_retried_or_relabelled(monkeypatch):
    calls=[]
    def handler(request):calls.append(request);return httpx.Response(429,json={'message':'rate limited'})
    mock_transport(monkeypatch,handler)
    with pytest.raises(academic.AcademicError,match='SEMANTICSCHOLAR_RATE_LIMITED_RETRY_LATER'):
        academic.request_page('semanticscholar','Thai electric vehicle',settings(),0)
    assert len(calls)==1

def test_arxiv_atom_preprint_scope_and_version_identity(monkeypatch):
    monkeypatch.setattr(extra,'throttle_arxiv',lambda:None)
    def handler(request):
        assert request.url.host=='export.arxiv.org' and request.url.params['start']=='0'
        query=request.url.params['search_query']
        assert 'submittedDate:[202001010000 TO 202612312359]' in query
        assert 'all:"electric vehicle"' in query
        return httpx.Response(200,text='''<feed xmlns="http://www.w3.org/2005/Atom"><entry><id>http://arxiv.org/abs/2601.12345v2</id><title>Thailand electric vehicle consumer market</title><summary>Thailand electric vehicle market demand and consumer preferences based on survey evidence. Thailand electric vehicle market study.</summary><published>2026-01-10T00:00:00Z</published><author><name>Test Author</name></author></entry></feed>''')
    mock_transport(monkeypatch,handler)
    rows,ended=academic.request_page('arxiv','Thailand electric vehicle market growth',settings(until_year=2026),0)
    assert ended and len(rows)==1
    item=rows[0]
    assert item['index_id']=='https://arxiv.org/abs/2601.12345'
    assert item['url'].endswith('v2') and '预印本' in item['publication_type']
    assert academic.identity(item)=='arxiv:https://arxiv.org/abs/2601.12345'

def test_extra_provider_reuses_candidates_and_doi_dedup(monkeypatch):
    c=client();sample={**paper(8100),'provider':'arxiv','index_id':'https://arxiv.org/abs/2601.12345','url':'https://arxiv.org/abs/2601.12345v1','publication_type':'arXiv 预印本；同行评审状态未核验'}
    result,_=prepare(monkeypatch,'arxiv',items=[sample],auto_review=False)
    assert result['counts']['added']==1
    item=c.get('/api/academic/candidates').json()['items'][0]
    assert '预印本' in item['record']['research']['type']
    result,_=prepare(monkeypatch,'semanticscholar',items=[{**sample,'provider':'semanticscholar'}],auto_review=False)
    assert result['counts']['added']==0 and result['counts']['duplicates']==1

def test_new_hosts_are_exact_allowlist_not_suffixes():
    for host in ('evat.or.th','www.gaikindo.or.id','www.mida.gov.my','www.lta.gov.sg'):
        assert valid_url('https://'+host+'/news')
        with pytest.raises(ValueError):valid_url('https://'+host+'.evil.test/news')

def test_evat_attachment_api_keeps_pdf_scope_and_rejects_foreign_urls(monkeypatch):
    feed=next(f for f in discovery.FEEDS if f['id']=='discovery:evat-statistics')
    class Robots:
        def can_fetch(self,*args):return True
    data=[{'mime_type':'application/pdf','source_url':'https://evat.or.th/wp-content/uploads/2026/10/Poster09_Current-Status_2026_Sep.pdf'},
          {'mime_type':'image/png','source_url':'https://evat.or.th/wp-content/uploads/2026/Current-Status.png'},
          {'mime_type':'application/pdf','source_url':'https://evil.test/Current-Status.pdf'},
          {'mime_type':'application/pdf','source_url':'https://evat.or.th/wp-content/uploads/2026/meeting-minutes.pdf'}]
    original=httpx.Client
    monkeypatch.setattr(discovery.httpx,'Client',lambda **kw:original(transport=httpx.MockTransport(lambda req:httpx.Response(200,json=data)),**kw))
    rows=discovery.attachment_links(feed,Robots())
    assert len(rows)==1 and 'registration statistics' in rows[0][1]

def test_institutional_research_cannot_be_relabelled_as_policy(monkeypatch):
    c=client()
    from test_discovery import mock_site
    url='https://www.eria.org/publications/thailand-electric-vehicle-market'
    mock_site(monkeypatch,links='<a href="'+url+'">Thailand electric vehicle market study</a>')
    discovery.scan('discovery:eria-publications','admin',False)
    item=c.get('/api/discovery/candidates').json()['items'][0]
    assert item['record']['researchOnly'] and item['record']['sourceCategory']=='研究机构'
    payload={'action':'publish','title':item['record']['title'],'country':'泰国','industry':'新能源汽车','kind':'政策公告','published':'2026','summary':'Reviewed research summary','period':'2025','scope':'Research, not current law','confirmed':True}
    path='/api/discovery/candidates/'+item['url_key']+'/decision'
    assert c.post(path,json=payload).status_code==422
    response=c.post(path,json={**payload,'kind':'学术研究与行业调查'})
    assert response.status_code==200
    row=c.get('/api/sources/'+response.json()['source_id']).json()
    assert row['research']['studyPeriod']=='2025' and row['kind']=='学术研究与行业调查'
    from app.qa_service import retrieve
    assert retrieve('进口关税','泰国','新能源汽车',[row])==([],[])

@pytest.mark.parametrize('index_id',['https://arxiv.org/abs/2601.12345','https://www.semanticscholar.org/paper/'+'a'*40])
def test_new_platform_identifier_is_traceable_without_fabricating_doi(monkeypatch,index_id):
    from test_academic_review import seed,model,payload
    from app.academic_review import evaluate
    _,item=seed(monkeypatch);model(monkeypatch,payload())
    record=item['record'];record['research'].update(doi='',indexId=index_id)
    result=evaluate(item,record)
    assert result['dimensions']['bibliography']['score']==20
    assert not record['research']['doi']
