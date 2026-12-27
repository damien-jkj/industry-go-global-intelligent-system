"""Bounded discovery from official listing pages, separate from existing URL monitoring."""
from .refresh_service import read_failure
import hashlib,json,re,time,uuid
from html.parser import HTMLParser
from urllib.parse import urljoin,urlparse,urlunparse,parse_qsl,urlencode,unquote
from urllib.robotparser import RobotFileParser
import httpx
from sqlalchemy import select,insert,update
from sqlalchemy.exc import IntegrityError
from .watch_settings import get_options
from .database import engine,metadata,watches,refresh_jobs,discoveries,sources
from .store import read_sources
from .refresh_service import valid_url,fetch_text,make_summary,ensure_watch
from .discovery_filter import options as filter_options,rank_links,assess

from .source_catalog import EXTRA_FEEDS,EV_TERMS
AGENT='GoGlobalEvidenceMonitor'
FEEDS=[
 {'id':'discovery:iea-reports','name':'IEA · 最新研究报告','publisher':'国际能源署 IEA','url':'https://www.iea.org/reports','paths':['/reports/'],'countries':[]},
 {'id':'discovery:iea-news','name':'IEA · 新闻与市场分析','publisher':'国际能源署 IEA','url':'https://www.iea.org/news','paths':['/news/','/commentaries/'],'countries':[]},
 {'id':'discovery:ita-market','name':'美国商务部 · 市场情报','publisher':'美国商务部国际贸易署 ITA','url':'https://www.trade.gov/market-intelligence','paths':['/market-intelligence/'],'countries':[]},
 {'id':'discovery:singstat','name':'新加坡统计局 · 数据发布','publisher':'新加坡统计局 SingStat','url':'https://www.singstat.gov.sg/news','paths':['/news/'],'countries':['新加坡']},
]
FEEDS.extend(EXTRA_FEEDS)
for feed in FEEDS:
    feed.setdefault('category','国际组织' if 'iea' in feed['id'] else '政府部门')
    feed.setdefault('access_mode','automatic')
COUNTRIES={'泰国':['thailand','thai'],'印度尼西亚':['indonesia','indonesian'],'越南':['viet nam','vietnam','vietnamese'],'马来西亚':['malaysia','malaysian'],'新加坡':['singapore'],'菲律宾':['philippines','philippine']}
from .markets import MARKETS
for market in MARKETS.values():
    COUNTRIES.setdefault(market['name'],[market['en'].lower()])
for name,alias in [('美国','united states of america'),('美国','usa'),('韩国','republic of korea'),('阿联酋','uae'),('土耳其','türkiye'),('捷克','czech republic')]:
    COUNTRIES[name].append(alias)
TOPICS={'新能源汽车':['electric car','electric vehicle','ev market','ev sales','battery electric']+EV_TERMS}

def canonical_url(url):
    p=urlparse(url)
    if p.scheme not in ('http','https') or not p.hostname:return ''
    # Preserve meaningful queries; discard known tracking only.
    query=[(k,v) for k,v in parse_qsl(p.query,keep_blank_values=True) if not k.lower().startswith('utm_') and k.lower() not in ('fbclid','gclid')]
    return urlunparse((p.scheme.lower(),p.netloc.lower(),p.path.rstrip('/') or '/', '',urlencode(sorted(query)),''))

class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[];self.current=None;self.parts=[];self.published=''
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='a':self.current=a.get('href');self.parts=[]
        if tag=='meta' and a.get('property',a.get('name','')).lower() in ('article:published_time','datepublished','date'):
            self.published=a.get('content','')[:100]
        if tag=='time' and not self.published:self.published=a.get('datetime','')[:100]
    def handle_data(self,data):
        if self.current:self.parts.append(data)
    def handle_endtag(self,tag):
        if tag=='a' and self.current:
            self.links.append((self.current,' '.join(' '.join(self.parts).split())))
            self.current=None;self.parts=[]

def download_html(url):
    with httpx.Client(timeout=15,follow_redirects=False,headers={'User-Agent':AGENT+'/0.2 (course research; low rate)'}) as client:
        for _ in range(4):
            valid_url(url)
            with client.stream('GET',url) as r:
                if r.status_code in (301,302,303,307,308):url=urljoin(url,r.headers.get('location',''));continue
                r.raise_for_status()
                if not any(x in r.headers.get('content-type','').lower() for x in ('html','text/plain')):raise ValueError('HTML_REQUIRED')
                content=bytearray()
                for chunk in r.iter_bytes():
                    content.extend(chunk)
                    if len(content)>2_000_000:raise ValueError('PAGE_TOO_LARGE')
                html=bytes(content).decode(r.encoding or 'utf-8',errors='replace')
                if any(s in html.lower() for s in ('verify you are human','captcha challenge','access denied','just a moment...')):raise ValueError('CONTENT_UNAVAILABLE')
                return html,url
    raise ValueError('REDIRECT_LIMIT')

def robots_for(url):
    p=urlparse(url);robots_url=f'{p.scheme}://{p.netloc}/robots.txt'
    try:body,_=download_html(robots_url)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code in (404,410):body=''
        else:raise
    parser=RobotFileParser();parser.parse(body.splitlines());return parser

def has_term(text,term):return bool(re.search(r'(?<![a-z])'+re.escape(term)+r'(?![a-z])',text,re.I))
def classify(title,text,feed):
    content=(title+' '+text).lower()
    countries=feed['countries'] or [c for c,aliases in COUNTRIES.items() if any(has_term(content,a) for a in aliases)]
    industries=[i for i,terms in TOPICS.items() if any(has_term(content,t) for t in terms)]
    return countries,industries

def listing_links(html,base,feed):
    parser=Links();parser.feed(html);found={}
    for href,title in parser.links:
        url=canonical_url(urljoin(base,href));p=urlparse(url)
        if p.hostname!=urlparse(feed['url']).hostname or not any(p.path.startswith(prefix) for prefix in feed['paths']):continue
        if feed.get('query_rules') and not all(dict(parse_qsl(p.query)).get(k) in allowed for k,allowed in feed['query_rules'].items()):continue
        if title.strip().lower() in ('read more','learn more','more','อ่านเพิ่มเติม','selengkapnya') or len(title)<8:
            title=unquote(p.path.rsplit('/',2)[-2] if p.path.endswith('/') else p.path.rsplit('/',1)[-1]).replace('-',' ').replace('_',' ')
        if len(title)<8 or url==canonical_url(feed['url']):continue
        # Filter on article titles before fetching bodies, bounding unrelated traffic.
        if not any(has_term(title,t) for terms in TOPICS.values() for t in terms):continue
        try:valid_url(url)
        except ValueError:continue
        found.setdefault(url,title[:500])
    # A date in the URL is a sorting hint, never an asserted publication date.
    def recent(item):
        match=re.search(r'/(20[0-3][0-9])/(\d{1,2})(?:/|$)',item[0])
        return (int(match[1]),int(match[2])) if match else (0,0)
    return sorted(found.items(),key=recent,reverse=True)[:40]

def article_text(url,feed,robots):
    # IEA report landing pages often contain only an abstract. Follow the actual
    # online executive-summary link once, rather than classifying the abstract.
    if feed['id']=='discovery:iea-reports':
        html,base=download_html(url);parser=Links();parser.feed(html)
        for href,label in parser.links:
            target=canonical_url(urljoin(base,href))
            if target.startswith(canonical_url(base)+'/') and ('executive-summary' in urlparse(target).path or 'executive summary' in label.lower()):
                valid_url(target)
                if robots.can_fetch(AGENT,target):return fetch_text(target)
    return fetch_text(url)

def scan(feed_id,actor,use_ai=True,scheduled=False,filters=None):
    policy=filter_options(filters)
    feed=next((f for f in FEEDS if f['id']==feed_id),None)
    if not feed:raise ValueError('FEED_NOT_FOUND')
    if feed.get('access_mode')=='manual':return {'feed_id':feed_id,'status':'manual_only','notes':[feed['access_note']]}
    published=read_sources();ensure_watch(feed_id);e=engine();now=time.time()
    with e.begin() as c:
        claim=update(watches).where(watches.c.source_id==feed_id,watches.c.lease_until<=now)
        if scheduled:claim=claim.where(watches.c.enabled==1,watches.c.next_due<=now)
        if c.execute(claim.values(lease_until=now+1800)).rowcount!=1:return {'status':'busy','feed_id':feed_id}
        watch=c.execute(select(watches).where(watches.c.source_id==feed_id)).mappings().one()
        if scheduled:
            saved=get_options(c,feed_id)
            use_ai=saved.get('use_ai',False)
            policy=filter_options(saved.get('filters'))
        job=uuid.uuid4().hex;c.execute(insert(refresh_jobs).values(id=job,source_id=feed_id,actor=actor,started=now,status='running'))
    counts={'links':0,'fetched':0,'added':0,'duplicates':0,'irrelevant':0,'failed':0,'deferred':0,'filtered':0};errors=[];state='failed';filter_reasons={};filtered_samples=[]
    with e.connect() as c:previous=list(c.execute(select(discoveries.c.url)).scalars())
    known={canonical_url(r['url']) for r in published}|{canonical_url(u) for u in previous};hashes={r.get('snapshotHash') for r in published if r.get('snapshotHash')}
    try:
        robots=robots_for(feed['url'])
        if not robots.can_fetch(AGENT,feed['url']):raise ValueError('ROBOTS_DISALLOWED')
        if feed.get('format')=='wordpress_media':
            links=attachment_links(feed,robots)
        else:
            html,base=download_html(feed['url'])
            links=listing_links(html,base,feed)
        links=rank_links(links,COUNTRIES,TOPICS,policy);counts['links']=len(links)
        if not links:
            state='no_links';errors.append('栏目未提取到相关静态文章链接；可能暂无匹配或页面使用动态加载，不能据此判断网站无更新')
        else:
            state='completed'
            for url,title in links:
                url=canonical_url(url)
                with e.connect() as c:prior=c.execute(select(discoveries.c.url_key).where(discoveries.c.url_key==hashlib.sha256(url.encode()).hexdigest())).first()
                if url in known or any(k.startswith(url+'/') for k in known) or prior:counts['duplicates']+=1;continue
                if counts['fetched']>=3:counts['deferred']+=1;continue
                if not robots.can_fetch(AGENT,url):counts['failed']+=1;continue
                try:
                    counts['fetched']+=1
                    time.sleep(1)
                    text,final=article_text(url,feed,robots)
                    final=canonical_url(final)
                    if urlparse(final).hostname!=urlparse(feed['url']).hostname:raise ValueError('CROSS_SITE_REDIRECT')
                    key=hashlib.sha256(final.encode()).hexdigest();digest=hashlib.sha256(text.encode()).hexdigest()
                    with e.connect() as c:
                        duplicate=c.execute(select(discoveries.c.url_key).where((discoveries.c.url_key==key)|(discoveries.c.body_hash==digest))).first()
                    if final in known or digest in hashes or duplicate:counts['duplicates']+=1;continue
                    countries,industries=classify(title,text,feed)
                    evaluation=assess(title,text,countries,industries,COUNTRIES,TOPICS,policy)
                    if not evaluation['accepted']:
                        counts['filtered']+=1
                        if any(r in evaluation['reasons'] for r in ('country_scope','industry_scope')):counts['irrelevant']+=1
                        for reason in evaluation['reasons']:filter_reasons[reason]=filter_reasons.get(reason,0)+1
                        if len(filtered_samples)<5:filtered_samples.append({'title':title,'score':evaluation['score'],'reasons':evaluation['reasons']})
                        continue
                    countries=evaluation['countries'];industries=evaluation['industries']
                    summary='';model=False
                    if use_ai:
                        try:summary,model,_=make_summary(text[:12000],final,{'country':' / '.join(countries),'industry':' / '.join(industries),'title':title})
                        except Exception:errors.append('某篇原文取得成功，但 AI 摘要失败，可人工填写')
                    record={'title':title,'publisher':feed['publisher'],'countries':countries,'industries':industries,'published':'未核验','listing_url':feed['url'],'collectionFilter':evaluation,'sourceCategory':feed['category'],'sourceName':feed['name'],'researchOnly':bool(feed.get('research_only'))}
                    import os
                    if model and summary and os.getenv('TRUST_V5')=='1' and os.getenv('TRUST_PAGES')=='1':
                        from .trust_score import page
                        try:
                            record['pageTrust']=page(record,text[:12000],summary)
                        except Exception:
                            record['pageTrust']=dict(note='双模型评分未完成，请人工核对')
                    if feed.get('research_only'):
                        record.update(kind='学术研究与行业调查',research={'type':'机构研究报告','originalTitle':title,'abstract':text[:6000],'studyPeriod':'未载明','access':'报告介绍页或正文节选；未保证取得全文','evidenceLevel':'page_excerpt','limitations':'机构研究参考，不作为现行法规依据','indexProvider':feed['publisher']})
                    try:
                        with e.begin() as c:c.execute(insert(discoveries).values(url_key=key,feed_id=feed_id,url=final,body_hash=digest,body_text=text[:12000],record=json.dumps(record,ensure_ascii=False),summary=summary,model_used=int(model),status='pending',created=time.time()))
                        counts['added']+=1;known.add(final);hashes.add(digest)
                    except IntegrityError:counts['duplicates']+=1
                except Exception as exc:
                    counts['failed']+=1;errors.append(read_failure(exc))
    except Exception as exc:
        state='failed'
        errors.append(read_failure(exc))
    finally:
        if state == 'completed' and counts['failed']:
            processed = counts['added'] + counts['filtered'] + counts['duplicates']
            state = 'partial' if processed else 'failed'
            if not errors:
                errors.append('站点规则不允许读取原文')
        # Keep valid JSON within the existing 300-character job column.
        codes={'navigation':'N','thin_content':'T','country_scope':'C','industry_scope':'I','no_quantity':'Q','low_relevance':'R'}
        summary={'counts':counts,'filter_counts':{codes[k]:v for k,v in filter_reasons.items()},'notes':[n[:50] for n in errors[:1]]}
        message=json.dumps(summary,ensure_ascii=False,separators=(',',':'))
        if len(message)>300:
            summary['notes']=[];message=json.dumps(summary,ensure_ascii=False,separators=(',',':'))
        with e.begin() as c:
            c.execute(update(watches).where(watches.c.source_id==feed_id).values(last_checked=time.time(),last_success=time.time() if state=='completed' else watch['last_success'],next_due=time.time()+watch['interval_hours']*3600,lease_until=0))
            c.execute(update(refresh_jobs).where(refresh_jobs.c.id==job).values(status=state,message=message,finished=time.time()))
    return {'job_id':job,'feed_id':feed_id,'status':state,**counts,'notes':errors[:5],'filter_reasons':filter_reasons,'filtered_samples':filtered_samples,'filter_policy':policy}


def attachment_links(feed,robots):
    """EVAT's public WordPress media API exposes PDF links absent from HTML."""
    url=feed['listing_url'];valid_url(url)
    if not robots.can_fetch(AGENT,url):raise ValueError('ROBOTS_DISALLOWED')
    with httpx.Client(timeout=15,follow_redirects=False,headers={'User-Agent':AGENT+'/0.3'}) as client:
        with client.stream('GET',url) as response:
            response.raise_for_status();raw=bytearray()
            for chunk in response.iter_bytes():
                raw.extend(chunk)
                if len(raw)>2_000_000:raise ValueError('PAGE_TOO_LARGE')
            data=json.loads(raw)
    if not isinstance(data,list):raise ValueError('INVALID_MEDIA_RESPONSE')
    found=[]
    for row in data:
        if not isinstance(row,dict) or row.get('mime_type')!='application/pdf':continue
        target=canonical_url(row.get('source_url',''));p=urlparse(target)
        if p.hostname!=urlparse(feed['url']).hostname or not any(p.path.startswith(path) for path in feed['paths']):continue
        if not re.search(r'current[-_ ]?status',unquote(p.path),re.I):continue
        valid_url(target)
        found.append((target,'Thailand EV registration statistics '+unquote(p.path.rsplit('/',1)[-1])))
    return sorted(found,key=lambda item:item[0],reverse=True)[:30]
