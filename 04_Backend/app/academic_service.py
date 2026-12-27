"""Bounded academic metadata/abstract discovery via fixed official APIs."""
import hashlib,json,os,re,time,uuid
from datetime import date
from html.parser import HTMLParser
from urllib.parse import quote,urlparse
import httpx
from sqlalchemy import select,insert,update
from sqlalchemy.exc import IntegrityError
from .database import engine,metadata,academic_configs,academic_jobs,watches,refresh_jobs,discoveries
from .refresh_service import ensure_watch,make_summary
from .discovery_service import COUNTRIES,has_term,canonical_url
from .store import read_sources
from .scope import academic_params
from . import academic_extra
from .job_control import check_stop,TaskStopped,interruptible_call,managed_job,recover_jobs,claim_slot,finish_job,require_running

PROVIDERS=[{'id':'crossref','name':'Crossref · DOI 文献索引','url':'https://www.crossref.org/','description':'出版社登记的题名、DOI、期刊和可用摘要；收录不等于质量认证。'},
 {'id':'openalex','name':'OpenAlex · 开放学术索引','url':'https://openalex.org/','description':'文献、作者、期刊及可用摘要；大批量访问建议配置自己的 API key。'}]
PROVIDERS.extend(academic_extra.PROVIDERS)
TOPICS={'新能源汽车':['electric vehicle','electric vehicles','electric car','electric cars','battery electric','ev adoption','ev market','electric mobility','ev charging','charging infrastructure','battery supply chain']}
DIRECTIONS={
 '市场规模与增长':{'query':'market growth','terms':['market','market size','market growth','economic growth','gdp','gross domestic product','sales','revenue','demand','market share','consumption','retail']},
 '消费需求与偏好':{'query':'consumer demand','terms':['consumer','consumers','demand','preference','preferences','purchase','purchasing','online shopping','shoppers']},
 '市场趋势与预测':{'query':'market trends forecasting','terms':['trend','trends','forecast','forecasting','prediction','predicting','projection','projections','outlook']},
 '渠道与竞争格局':{'query':'distribution channels competition','terms':['channel','channels','competition','competitive','platform','platforms','marketplace','distribution','pricing']},
 '供应链与物流':{'query':'supply chain logistics','terms':['supply chain','logistics','warehouse','warehousing','fulfilment','fulfillment','delivery','transport']},
 '投资与产业布局':{'query':'investment industrial development','terms':['investment','investments','industrial','industry development','manufacturing','foreign direct investment','location']},
 '贸易与市场准入':{'query':'international trade market access','terms':['trade','market access','tariff','tariffs','import','imports','export','exports','barrier','barriers']}
}
QUERY={'新能源汽车':'electric vehicle'}
DEFAULT_DIRECTIONS=['市场规模与增长','消费需求与偏好','市场趋势与预测']
QUERY_PAGE_BUDGET=18

def search_queries(params):
    if params.get('research_targets'):
        return [search_queries({**params,'research_targets':None,'countries':[country],'keywords':term})[0]
                for country,term in params['research_targets']]
    directions=params.get('research_directions',DEFAULT_DIRECTIONS)
    keywords=params.get('keywords','').strip()
    return [(country,industry,direction,' '.join(x for x in [COUNTRIES[country][0],QUERY[industry],DIRECTIONS[direction]['query'],keywords] if x)) for country in params['countries'] for industry in params['industries'] for direction in directions]

def matched_directions(content,selected):
    return [name for name in selected if any(has_term(content,t) for t in DIRECTIONS[name]['terms'])]
from .markets import DEFAULT_MARKETS
DEFAULT={'countries':list(DEFAULT_MARKETS),'industries':list(TOPICS),'research_directions':DEFAULT_DIRECTIONS,'keywords':'','from_year':2020,'until_year':date.today().year,'limit':100,'sort':'relevance','require_abstract':True,'use_ai':False,'ai_limit':5,'auto_review':True}
class AcademicError(Exception):pass
class Plain(HTMLParser):
    def __init__(self):super().__init__();self.parts=[]
    def handle_data(self,data):self.parts.append(data)
def clean(value):
    if not isinstance(value,str):return ''
    p=Plain();p.feed(value[:100000]);return ' '.join(' '.join(p.parts).split())
def doi(value):
    value=str(value or '').strip().lower()
    value=re.sub(r'^https?://(?:dx\.)?doi.org/','',value)
    return value if re.fullmatch(r'10\.\d{4,9}/[^\s]+',value) else ''
def identity(item):
    return 'doi:'+item['doi'] if item.get('doi') else item.get('provider','openalex')+':'+item.get('index_id',item['url'])
def title_key(title,year):return re.sub(r'\W+','',str(title).casefold())+':'+str(year)[:4]
def invert(index):
    if not isinstance(index,dict):return ''
    words={}
    for word,positions in index.items():
        if not isinstance(word,str) or not isinstance(positions,list):continue
        for pos in positions:
            if isinstance(pos,int) and 0<=pos<12000:words[pos]=word
    return ' '.join(words[p] for p in sorted(words))[:20000]
def normalise(provider,row):
    if not isinstance(row,dict):return None
    if provider not in ('crossref','openalex'):return academic_extra.normalise(provider,row,clean,doi)
    if provider=='crossref':
        if row.get('type')!='journal-article':return None
        title=clean((row.get('title') or [''])[0]);identifier=doi(row.get('DOI'))
        if not identifier:return None
        parts=(row.get('published',row.get('published-print',row.get('issued',{}))).get('date-parts') or [[]])[0]
        published='-'.join(str(n).zfill(2) if i else str(n) for i,n in enumerate(parts[:3]))
        authors=[' '.join(filter(None,[a.get('given'),a.get('family')])) for a in row.get('author',[])[:30]]
        journal=(row.get('container-title') or ['未载明'])[0]
        result={'title':title,'doi':identifier,'url':'https://doi.org/'+quote(identifier,safe='/'),'abstract':clean(row.get('abstract',''))[:20000],'published':published,'authors':authors,'journal':journal,'publisher':row.get('publisher') or '未载明','index_id':identifier,'cited_by':row.get('is-referenced-by-count',0),'integrity_flag':bool(row.get('update-to'))}
    else:
        if row.get('type') not in ('article','journal-article'):return None
        title=clean(row.get('display_name',''));identifier=doi(row.get('doi'));index_id=row.get('id','')
        if not identifier and not re.fullmatch(r'https://openalex.org/W\d+',index_id):return None
        source=(row.get('primary_location') or {}).get('source') or {}
        result={'title':title,'doi':identifier,'url':'https://doi.org/'+quote(identifier,safe='/') if identifier else index_id,'abstract':invert(row.get('abstract_inverted_index')),'published':row.get('publication_date') or str(row.get('publication_year') or ''),'authors':[a.get('author',{}).get('display_name','') for a in row.get('authorships',[])[:30]],'journal':source.get('display_name') or '未载明','publisher':source.get('host_organization_name') or '未载明','index_id':index_id,'cited_by':row.get('cited_by_count',0),'integrity_flag':bool(row.get('is_retracted') or row.get('is_paratext'))}
    if len(title)<8:return None
    result['title']=result['title'][:500]
    result['authors']=[str(a)[:100] for a in result['authors'][:20]]
    result['journal']=str(result['journal'])[:300]
    result['publisher']=str(result['publisher'])[:300]
    result['provider']=provider;return result

def request_page(provider,query,params,page):
    if provider not in ('crossref','openalex'):
        try:return academic_extra.request_page(provider,query,params,page,clean,doi)
        except academic_extra.ProviderError as exc:raise AcademicError(str(exc)) from None
    # The URL and host are constants; users cannot submit fetch targets.
    headers={'User-Agent':'GoGlobalAcademicResearch/0.1'}
    contact=os.environ.get('ACADEMIC_CONTACT_EMAIL','').strip()
    if contact:headers['User-Agent']+=' (mailto:'+contact+')'
    if provider=='crossref':
        filters=['type:journal-article',f"from-pub-date:{params['from_year']}-01-01",f"until-pub-date:{params['until_year']}-12-31"]
        if params['require_abstract']:filters.append('has-abstract:true')
        payload={'query':query,'filter':','.join(filters),'rows':50,'offset':page*50,'sort':'published' if params.get('sort')=='newest' else 'score','order':'desc'}
        if contact:payload['mailto']=contact
        url='https://api.crossref.org/works'
    else:
        key=os.environ.get('OPENALEX_API_KEY','')
        if page>0 and not key:raise AcademicError('OPENALEX_KEY_REQUIRED_FOR_PAGING')
        if key:headers['Authorization']='Bearer '+key
        payload={'search':query,'filter':f"from_publication_date:{params['from_year']}-01-01,to_publication_date:{params['until_year']}-12-31,type:article",'per-page':50,'page':page+1,'sort':'publication_date:desc' if params.get('sort')=='newest' else 'relevance_score:desc'}
        if params['require_abstract']:payload['filter']+=',has_abstract:true'
        url='https://api.openalex.org/works'
    try:
        with httpx.Client(timeout=25,follow_redirects=False) as client:
            with client.stream('GET',url,params=payload,headers=headers) as response:
                if response.status_code in (401,403):raise AcademicError(provider.upper()+'_ACCESS_OR_KEY_REQUIRED')
                if response.status_code==429:raise AcademicError(provider.upper()+'_RATE_LIMITED_RETRY_LATER')
                response.raise_for_status();raw=bytearray()
                for chunk in response.iter_bytes():
                    raw.extend(chunk)
                    if len(raw)>8_000_000:raise AcademicError('RESPONSE_TOO_LARGE')
                data=json.loads(raw)
    except AcademicError:raise
    except httpx.HTTPStatusError as exc:
        raise AcademicError(f'{provider.upper()}_HTTP_{exc.response.status_code}') from None
    except Exception as exc:raise AcademicError(provider.upper()+'_REQUEST_FAILED_'+type(exc).__name__) from None
    items=data.get('message',{}).get('items') if provider=='crossref' else data.get('results')
    if not isinstance(items,list):raise AcademicError('INVALID_PROVIDER_RESPONSE')
    normalised=[]
    for raw in items:
        try:
            item=normalise(provider,raw)
            if item:normalised.append(item)
        except (TypeError,ValueError,KeyError,AttributeError,IndexError):continue
    return normalised,len(items)<50

def config(provider):
    e=engine();metadata.create_all(e)
    with e.connect() as c:row=c.execute(select(academic_configs).where(academic_configs.c.provider==provider)).mappings().first()
    return academic_params({**DEFAULT,**json.loads(row['body'])} if row else dict(DEFAULT))

def save_config(provider,params):
    params=academic_params({**DEFAULT,**params})
    e=engine();metadata.create_all(e)
    with e.begin() as c:
        row=c.execute(select(academic_configs).where(academic_configs.c.provider==provider).with_for_update()).mappings().first()
        # Query/date changes reset page offsets; changing caps or AI does not.
        same=row and all(json.loads(row['body']).get(k)==params[k] for k in ['countries','industries','research_directions','keywords','from_year','until_year','require_abstract','sort'])
        body=json.dumps(params,ensure_ascii=False)
        if row:c.execute(update(academic_configs).where(academic_configs.c.provider==provider).values(body=body,paging=row['paging'] if same else '{}'))
        else:c.execute(insert(academic_configs).values(provider=provider,body=body,paging='{}'))

def create_job(provider,actor,params=None,scheduled=False):
    if provider not in {p['id'] for p in PROVIDERS}:raise ValueError('PROVIDER_NOT_FOUND')
    recover_jobs()
    params=academic_params(params or config(provider));feed_id='academic:'+provider;ensure_watch(feed_id);e=engine();now=time.time()
    with e.begin() as c:
        if not claim_slot(c,provider,now,scheduled):return None
        job=uuid.uuid4().hex
        body={'runtime_tracking':True,'submitted_at':now,'scheduled':scheduled,'params':params,'actor':actor,'progress':'等待执行','counts':{'received':0,'added':0,'duplicates':0,'irrelevant':0,'metadata_only':0,'ai_used':0,'ai_attempts':0},'notes':[]}
        c.execute(insert(academic_jobs).values(id=job,provider=provider,status='running',body=json.dumps(body,ensure_ascii=False),created=now))
        c.execute(insert(refresh_jobs).values(id=job,source_id=feed_id,actor=actor,started=now,status='running'))
    return job

@managed_job
def run_job(job_id):
    e=engine()
    with e.connect() as c:
        job=c.execute(select(academic_jobs).where(academic_jobs.c.id==job_id)).mappings().one()
        saved=c.execute(select(academic_configs).where(academic_configs.c.provider==job['provider'])).mappings().first()
    provider=job['provider'];body=json.loads(job['body']);params=academic_params(body['params']);counts=body['counts'];paging=json.loads(saved['paging']) if saved else {};state='failed';errors=[]
    refresh_newest=body.get('scheduled',False) and params['sort']=='newest'
    next_query_key='_scheduled_next' if refresh_newest else '_next'
    started=time.monotonic()
    def progress(value):
        body['progress']=value
        with e.begin() as c:
            changed=c.execute(update(academic_jobs).where(academic_jobs.c.id==job_id,academic_jobs.c.status=='running').values(body=json.dumps(body,ensure_ascii=False)))
            if changed.rowcount!=1:raise TaskStopped()
    from .academic_review import model_ready,create_review_job,run_review_job
    auto_review=params.get('auto_review',True) and model_ready()
    try:
        existing=read_sources()
        with e.connect() as c:pending=[json.loads(r) for r in c.execute(select(discoveries.c.record)).scalars()]
        known_doi={doi(r.get('research',{}).get('doi')) for r in existing+pending if r.get('research',{}).get('doi')}
        known_url={canonical_url(r.get('url','')) for r in existing}
        known_titles={title_key(r.get('research',{}).get('originalTitle') or r.get('title',''),r.get('published','')) for r in existing+pending}
        from .research_loop import ResearchLoop
        agent=ResearchLoop(params,body) if params.get('agent_targets') else None
        if agent:
            paging={}
        queries=search_queries(params)
        start=paging.get(next_query_key,0)%len(queries);queries=queries[start:]+queries[:start]
        for index,(country,industry,direction,query) in enumerate(queries):
            check_stop(job_id)
            if index>=QUERY_PAGE_BUDGET:body['notes'].append('本轮达到 18 个查询页上限，下一轮接续剩余研究方向');break
            if counts['added']>=params['limit'] or time.monotonic()-started>1500:break
            if agent:
                agent.begin(index,query)
            # New publications can move the first page between scheduled runs.
            page=0 if refresh_newest else paging.get(query,0)
            progress('检索 '+query+' · 第 '+str(page+1)+' 页')
            try:items,ended=interruptible_call(job_id,lambda:request_page(provider,query,params,page),timeout=90)
            except AcademicError as exc:
                errors.append(str(exc))
                if 'KEY_REQUIRED_FOR_PAGING' in str(exc):paging[query]=0;continue
                break
            if params.get('local_rank') and params.get('sort','relevance')=='relevance':
                from .local_rank import prioritize
                prioritize(items)
            counts['received']+=len(items);complete=True
            for item in items:
                check_stop(job_id)
                if time.monotonic()-started>1500:errors.append('TASK_TIME_BUDGET_REACHED');complete=False;break
                if counts['added']>=params['limit']:complete=False;break
                content=item['title']+' '+item['abstract'];identifier=item['doi'];key_title=title_key(item['title'],item['published'])
                matches=agent.relevant(content) if agent else matched_directions(content,[direction])
                if item['integrity_flag'] or not any(has_term(content,a) for a in COUNTRIES[country]) or not any(has_term(content,t) for t in TOPICS[industry]) or not matches:
                    counts['irrelevant']+=1
                    continue
                if (identifier and identifier in known_doi) or canonical_url(item['url']) in known_url or key_title in known_titles:counts['duplicates']+=1;continue
                abstract=item['abstract'];enough=len(abstract)>=80
                if params['require_abstract'] and not enough:counts['irrelevant']+=1;continue
                countries=[c for c,aliases in COUNTRIES.items() if any(has_term(content,a) for a in aliases)]
                industries=[i for i,terms in TOPICS.items() if any(has_term(content,t) for t in terms)]
                directions=matched_directions(content,params.get('research_directions',DEFAULT_DIRECTIONS))
                summary='';model=False
                if enough and params['use_ai'] and not auto_review and counts.get('ai_attempts',0)<params['ai_limit']:
                    counts['ai_attempts']=counts.get('ai_attempts',0)+1
                    progress('整理摘要 '+item['title'][:100])
                    try:
                        summary,model,note=interruptible_call(job_id,lambda:make_summary(abstract[:12000],item['url'],{'country':' / '.join(countries),'industry':' / '.join(industries),'title':item['title'],'research_directions':directions,'evidence_level':'abstract_only; preserve population, method, dates; no invented sample size'}))
                        counts['ai_used']+=int(model)
                        if not model:errors.append('MODEL_NOT_CONFIGURED_MANUAL_REVIEW_AVAILABLE')
                    except TaskStopped:raise
                    except Exception:errors.append('AI_SUMMARY_FAILED_MANUAL_REVIEW_AVAILABLE')
                research={'type':item.get('publication_type','学术索引论文'),'researchDirections':directions,'searchQuery':query,'originalTitle':item['title'],'authors':item['authors'],'studyPeriod':'研究数据采集期间尚待全文核验；发表日期 '+item['published'],'sampleSize':None,'sampleRegion':'尚待全文核验；检索提及 '+ ' / '.join(countries),'population':'研究对象待核验','method':'研究方法与抽样方式待人工核验','findings':[],'limitations':'仅据索引元数据及可用摘要；收录不证明期刊质量或同行评审，不将结果外推至全国。','doi':identifier,'access':'索引提供摘要；未读取论文全文' if enough else '仅题名及书目元数据；尚无可用摘要','dataset':'原始数据开放情况未核验','indexProvider':provider,'indexId':item['index_id'],'journal':item['journal'],'publisher':item['publisher'],'citedBy':item['cited_by'],'evidenceLevel':'abstract_only' if enough else 'metadata_only','abstract':abstract[:12000]}
                record={'title':item['title'],'publisher':item['publisher'],'countries':countries,'industries':industries,'published':item['published'] or '未载明','listing_url':next(p.get('api_url',p['url']) for p in PROVIDERS if p['id']==provider),'kind':'学术研究与行业调查','research':research}
                key=hashlib.sha256(identity(item).encode()).hexdigest();digest=hashlib.sha256((identity(item)+'\n'+abstract).encode()).hexdigest()
                try:
                    with e.begin() as c:
                        require_running(c,job_id)
                        c.execute(insert(discoveries).values(url_key=key,feed_id='academic:'+provider,url=item['url'],body_hash=digest,body_text=abstract[:12000],record=json.dumps(record,ensure_ascii=False),summary=summary,model_used=int(model),status='pending',created=time.time()))
                    counts['added']+=1;counts['metadata_only']+=int(not enough);known_doi.add(identifier);known_titles.add(key_title)
                    if agent:
                        agent.added(item['title'])
                        if agent.step['added']>=agent.quota:
                            break
                except IntegrityError:counts['duplicates']+=1
            if agent:
                agent.finish(queries,queries[index],len(items))
            if complete and not refresh_newest:paging[query]=0 if ended or page>=198 else page+1
            paging[next_query_key]=(start+index+1)%len(queries)
            progress('已发现 '+str(counts['added'])+' 篇候选')
            time.sleep(1)
        check_stop(job_id)
        state='partial' if errors and counts['added'] else 'failed' if errors else 'completed'
    except TaskStopped:
        state='stopped';errors.append('管理员已停止检索；已发现候选保留，不再启动后续 AI 审核')
    except Exception as exc:errors.append('TASK_FAILED_'+type(exc).__name__)
    finally:
        for step in body.get('steps',[]):
            if step['decision']=='正在检索':
                step['decision']='本轮中断，保留已有候选'
        body.update(notes=list(dict.fromkeys(body.get('notes',[])+errors))[:10],progress='任务已停止' if state=='stopped' else '任务结束',counts=counts)
        with e.begin() as c:
            row=c.execute(select(academic_jobs).where(academic_jobs.c.id==job_id).with_for_update()).mappings().one()
            # A recovered/terminal worker must not overwrite newer pagination.
            if row['status'] in ('running','stopping'):
                cfg=c.execute(select(academic_configs).where(academic_configs.c.provider==provider).with_for_update()).mappings().first()
                if cfg and json.loads(cfg['body'])==params:c.execute(update(academic_configs).where(academic_configs.c.provider==provider).values(paging=json.dumps(paging)))
        state=finish_job(job_id,state,body)
    if auto_review and state in ('completed','partial'):
        review_job=create_review_job(body['actor'],params['limit'],False,provider)
        if review_job:run_review_job(review_job)
    return {'status':state,**body}
