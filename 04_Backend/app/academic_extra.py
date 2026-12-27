"""Bounded public arXiv/Semantic Scholar adapters. Metadata/abstracts only."""
import json,os,re,time,threading
import xml.etree.ElementTree as ET
from urllib.parse import urlparse
import httpx

PROVIDERS=[
 {'id':'semanticscholar','name':'Semantic Scholar · 学术图谱','url':'https://www.semanticscholar.org/','api_url':'https://api.semanticscholar.org/graph/v1/paper/search','description':'题名、作者、DOI 和可用摘要；可能限流，建议配置独立 API key。'},
 {'id':'arxiv','name':'arXiv · 开放预印本','url':'https://arxiv.org/','api_url':'https://export.arxiv.org/api/query','description':'交通、电动车与充电研究预印本；未经同行评审的内容明确标注，不作为现行法规依据。'},
]
PROVIDERS.extend([
    {'id':'datacite','name':'DataCite · 研究与数据集','url':'https://commons.datacite.org/',
     'api_url':'https://api.datacite.org/dois','description':'研究报告、数据集及公开摘要说明。'},
    {'id':'europepmc','name':'Europe PMC · 环境与健康研究','url':'https://europepmc.org/',
     'api_url':'https://www.ebi.ac.uk/europepmc/webservices/rest/search',
     'description':'交通排放、电池环境影响与公共健康领域的文献和可用摘要。'},
])
class ProviderError(Exception):pass
_arxiv_lock=threading.Lock()
_arxiv_last=0.0

def throttle_arxiv():
    global _arxiv_last
    with _arxiv_lock:
        time.sleep(max(0,3-(time.monotonic()-_arxiv_last)))
        _arxiv_last=time.monotonic()

def normalise(provider,row,clean,doi):
    if not isinstance(row,dict):return None
    if provider=='datacite':
        a=row.get('attributes') or {}
        identifier=doi(a.get('doi'))
        title=next((clean(t.get('title')) for t in a.get('titles',[]) if t.get('title')), '')
        abstract=next((clean(d.get('description')) for d in a.get('descriptions',[]) if d.get('descriptionType')=='Abstract'), '')
        if not identifier or len(title)<8:return None
        return dict(title=title[:500],doi=identifier,url='https://doi.org/'+identifier,
                    abstract=abstract[:20000],published=str(a.get('publicationYear') or ''),
                    authors=[clean(x.get('name'))[:100] for x in a.get('creators',[])[:20]],
                    journal='未载明',publisher=clean(a.get('publisher')) or '未载明',
                    index_id='https://doi.org/'+identifier,cited_by=0,integrity_flag=False,
                    provider=provider,publication_type='DataCite 研究资源 · '+str((a.get('types') or {}).get('resourceTypeGeneral','Other')))
    if provider=='europepmc':
        source=str(row.get('source',''))
        pid=str(row.get('id',''))
        if not re.fullmatch(r'[A-Z]{3}',source) or not re.fullmatch(r'[A-Za-z0-9.-]+',pid):return None
        identifier=doi(row.get('doi'))
        index=f'https://europepmc.org/article/{source}/{pid}'
        title=clean(row.get('title'))
        if len(title)<8:return None
        return dict(title=title[:500],doi=identifier,url='https://doi.org/'+identifier if identifier else index,
                    abstract=clean(row.get('abstractText'))[:20000],published=row.get('firstPublicationDate') or str(row.get('pubYear','')),
                    authors=[x[:100] for x in clean(row.get('authorString')).split(', ')[:20] if x],
                    journal=clean(((row.get('journalInfo') or {}).get('journal') or {}).get('title')) or '未载明',
                    publisher='未载明',index_id=index,cited_by=row.get('citedByCount',0),
                    integrity_flag=bool(re.search('retract',str(row.get('pubTypeList','')),re.I)),
                    provider=provider,publication_type='Europe PMC 索引研究')
    title=clean(row.get('title',''));abstract=clean(row.get('abstract',''))[:20000]
    if len(title)<8:return None
    identifier=doi((row.get('externalIds') or {}).get('DOI'))
    if provider=='semanticscholar':
        pid=str(row.get('paperId',''))
        if not re.fullmatch(r'[a-fA-F0-9]{40}',pid):return None
        index='https://www.semanticscholar.org/paper/'+pid
        journal=(row.get('journal') or {}).get('name') or row.get('venue') or '未载明'
        return {'title':title[:500],'doi':identifier,'url':'https://doi.org/'+identifier if identifier else index,'abstract':abstract,'published':row.get('publicationDate') or str(row.get('year') or ''),'authors':[clean(a.get('name',''))[:100] for a in row.get('authors',[])[:20]],'journal':str(journal)[:300],'publisher':'未载明','index_id':index,'cited_by':row.get('citationCount',0),'integrity_flag':bool(row.get('isRetracted',False)),'provider':provider,'publication_type':'学术索引论文；同行评审状态未核验'}
    if provider=='arxiv':
        index=str(row.get('id','')).replace('http://arxiv.org/','https://arxiv.org/')
        if not re.fullmatch(r'https://arxiv.org/abs/(?:\d{4}\.\d{4,5}|[a-z-]+(?:\.[A-Z]{2})?/\d{7})(?:v\d+)?',index):return None
        identifier=doi(row.get('doi'))
        # Strip versions for identity; retain actual version URL for provenance.
        return {'title':title[:500],'doi':identifier,'url':index,'abstract':abstract,'published':str(row.get('published',''))[:10],'authors':[clean(a)[:100] for a in row.get('authors',[])[:20]],'journal':clean(row.get('journal_ref',''))[:300] or '未载明','publisher':'未载明','index_id':re.sub(r'v\d+$','',index),'cited_by':0,'integrity_flag':False,'provider':provider,'publication_type':'arXiv 预印本；同行评审状态未核验'}
    return None

def request_page(provider,query,params,page,clean,doi):
    if provider=='semanticscholar':
        if page>=20:return [],True  # API relevance search is limited to 1000.
        url=PROVIDERS[0]['api_url'];headers={'User-Agent':'GoGlobalAcademicResearch/0.2'}
        if os.environ.get('SEMANTIC_SCHOLAR_API_KEY'):headers['x-api-key']=os.environ['SEMANTIC_SCHOLAR_API_KEY']
        payload={'query':query.replace('-',' '),'year':str(params['from_year'])+'-'+str(params['until_year']),'limit':50,'offset':page*50,'fields':'title,abstract,authors,year,publicationDate,externalIds,journal,url,publicationTypes,venue,citationCount'}
    elif provider=='arxiv':
        throttle_arxiv();url=PROVIDERS[1]['api_url'];headers={'User-Agent':'GoGlobalAcademicResearch/0.2'}
        # Values become quoted literals, never executable arXiv query operators.
        tokens=[t for t in re.findall(r'[\w]+',query,flags=re.UNICODE) if t]
        head=query.split('electric vehicle',1)
        country_terms=re.findall(r'[\w]+',head[0])
        direction_terms=re.findall(r'[\w]+',head[1] if len(head)>1 else query)
        country=' AND '.join('all:"'+t+'"' for t in country_terms)
        subject='(all:"electric vehicle" OR all:"electric mobility" OR all:"EV charging" OR all:"battery supply chain")'
        direction='('+' OR '.join('all:"'+t+'"' for t in direction_terms)+')' if direction_terms else ''
        expression=' AND '.join(x for x in (country,subject,direction) if x)
        payload={'search_query':'('+expression+') AND submittedDate:['+str(params['from_year'])+'01010000 TO '+str(params['until_year'])+'12312359]','start':page*50,'max_results':50,'sortBy':'submittedDate' if params.get('sort')=='newest' else 'relevance','sortOrder':'descending'}
    elif provider in ('datacite','europepmc'):
        url=next(x['api_url'] for x in PROVIDERS if x['id']==provider)
        headers={'User-Agent':'GoGlobalAcademicResearch/0.2'}
        country,_,direction=query.partition('electric vehicle')
        words=re.findall(r'\w+',direction)[:12]
        country=' '.join(re.findall(r'\w+',country))
        query=(f'"{country}" AND ' if country else '')+'("electric vehicle" OR "electric vehicles" OR "electric cars" OR "electric mobility")'
        if words:query+=' AND ('+' OR '.join('"'+x+'"' for x in words)+')'
        start,end=params['from_year'],params['until_year']
        if provider=='datacite':
            payload={'query':query+f' AND publicationYear:[{start} TO {end}]','page[size]':50,'page[number]':page+1}
            if params.get('sort')=='newest':payload['sort']='-publicationYear'
        else:
            if page:return [],True
            payload={'query':query+f' AND FIRST_PDATE:[{start}-01-01 TO {end}-12-31]',
                     'format':'json','resultType':'core','pageSize':50,'cursorMark':'*'}
            if params.get('sort')=='newest':payload['sort']='FIRST_PDATE desc'
    else:raise ProviderError('PROVIDER_NOT_FOUND')
    try:
        with httpx.Client(timeout=25,follow_redirects=False) as client:
            with client.stream('GET',url,params=payload,headers=headers) as response:
                if response.status_code in (401,403):raise ProviderError(provider.upper()+'_ACCESS_OR_KEY_REQUIRED')
                if response.status_code==429:raise ProviderError(provider.upper()+'_RATE_LIMITED_RETRY_LATER')
                response.raise_for_status();raw=bytearray()
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw)>8_000_000:raise ProviderError('RESPONSE_TOO_LARGE')
        if provider=='semanticscholar':
            data=json.loads(raw);items=data.get('data')
            if not isinstance(items,list):raise ProviderError('INVALID_PROVIDER_RESPONSE')
            ended=data.get('next') is None or len(items)<50
        elif provider in ('datacite','europepmc'):
            data=json.loads(raw)
            items=data.get('data') if provider=='datacite' else data.get('resultList',{}).get('result')
            if not isinstance(items,list):raise ProviderError('INVALID_PROVIDER_RESPONSE')
            # Europe PMC uses cursor tokens. Rotate to the next query after its first page.
            ended=provider=='europepmc' or len(items)<50
        else:
            root=ET.fromstring(raw);ns={'a':'http://www.w3.org/2005/Atom','x':'http://arxiv.org/schemas/atom'}
            items=[]
            for entry in root.findall('a:entry',ns):
                if entry.findtext('a:id','',ns).startswith('http://arxiv.org/api/errors'):raise ProviderError('ARXIV_QUERY_FAILED')
                items.append({'id':entry.findtext('a:id','',ns),'title':entry.findtext('a:title','',ns),'abstract':entry.findtext('a:summary','',ns),'published':entry.findtext('a:published','',ns),'doi':entry.findtext('x:doi','',ns),'journal_ref':entry.findtext('x:journal_ref','',ns),'authors':[a.findtext('a:name','',ns) for a in entry.findall('a:author',ns)]})
            ended=len(items)<50
    except ProviderError:raise
    except httpx.HTTPStatusError as exc:
        raise ProviderError(f'{provider.upper()}_HTTP_{exc.response.status_code}') from None
    except Exception as exc:raise ProviderError(provider.upper()+'_REQUEST_FAILED_'+type(exc).__name__) from None
    result=[]
    for row in items:
        try:
            item=normalise(provider,row,clean,doi)
            if not item:continue
            year=int(str(item['published'])[:4])
            if not params['from_year']<=year<=params['until_year']:continue
            if params['require_abstract'] and len(item['abstract'])<80:continue
            result.append(item)
        except (ValueError,TypeError,KeyError,AttributeError):continue
    if provider=='semanticscholar' and params.get('sort')=='newest':result.sort(key=lambda r:r['published'],reverse=True)
    return result,ended
