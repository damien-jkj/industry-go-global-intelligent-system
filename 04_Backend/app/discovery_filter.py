"""Explainable, deterministic collection policy; scores are priorities, not truth ratings."""
import re

VERSION='go-global-discovery-v1'
DEFAULTS={'countries':[],'industries':[],'min_text_chars':120,'min_score':30,'require_quantitative':False,'prefer_market':True}
MARKET_TERMS=('market','sales','demand','growth','trend','production','capacity','retail','trade','investment','charging','市场','销量','需求','增长','趋势','产量','产能','贸易','投资','充电')
QUANTITY=re.compile(r'(?:\b(?:USD|THB|IDR|VND|MYR|SGD|PHP)\s*\d[\d,.]*|\d+(?:,\d{3})*(?:\.\d+)?\s*(?:%|percent\b|million\b|billion\b|thousand\b|units?\b|vehicles?\b|cars?\b|stations?\b|connectors?\b|USD\b|THB\b|亿元|万元|万辆|万台|万座|亿|辆|台|座|桩))',re.I)
NAVIGATION=re.compile(r'^(?:sign in|log in|privacy policy|cookie policy|careers|contact us|订阅|隐私政策|登录)(?:\b|\s|$)',re.I)

def options(value=None):
    return {**DEFAULTS,**(value or {})}

def matched(text,terms):
    return any(re.search(r'(?<![a-z])'+re.escape(t)+r'(?![a-z])',text,re.I) for t in terms)

def dimensions(title,text,country_aliases,industry_terms):
    numeric=list(dict.fromkeys(m.group(0) for m in QUANTITY.finditer(title+' '+text)))[:5]
    return {'industry_title':25 if matched(title,industry_terms) else 0,
            'industry_body':15 if matched(text,industry_terms) else 0,
            'country_title':20 if matched(title,country_aliases) else 0,
            'country_body':10 if matched(text,country_aliases) else 0,
            'quantitative':15 if numeric else 0,
            'market_topic':15 if matched(title+' '+text,MARKET_TERMS) else 0},numeric

def rank_links(links,country_terms,industry_terms,policy=None):
    """Stable priority before the existing three-fetch budget; never trust title as evidence."""
    p=options(policy)
    ct=[t for c,terms in country_terms.items() if not p['countries'] or c in p['countries'] for t in terms]
    it=[t for i,terms in industry_terms.items() if not p['industries'] or i in p['industries'] for t in terms]
    def score(item):
        d,_=dimensions(item[1],'',ct,it)
        if not p['prefer_market']:d['market_topic']=d['quantitative']=0
        return sum(d.values())
    return sorted(links,key=lambda item:-score(item))

def assess(title,text,countries,industries,country_terms,industry_terms,policy=None):
    p=options(policy);reasons=[]
    selected_c=[c for c in countries if not p['countries'] or c in p['countries']]
    selected_i=[i for i in industries if not p['industries'] or i in p['industries']]
    ct=[t for c in selected_c for t in country_terms.get(c,[])]
    it=[t for i in selected_i for t in industry_terms.get(i,[])]
    d,numeric=dimensions(title,text,ct,it)
    if not p['prefer_market']:d['market_topic']=d['quantitative']=0
    score=sum(d.values())
    if NAVIGATION.search(title.strip()):reasons.append('navigation')
    if len(re.sub(r'\s+','',text))<p['min_text_chars']:reasons.append('thin_content')
    if not selected_c:reasons.append('country_scope')
    if not selected_i:reasons.append('industry_scope')
    if p['require_quantitative'] and not numeric:reasons.append('no_quantity')
    if score<p['min_score']:reasons.append('low_relevance')
    return {'strategy':VERSION,'accepted':not reasons,'score':score,'dimensions':d,'reasons':reasons,
            'numeric_clues':numeric,'countries':selected_c,'industries':selected_i,'criteria':p,
            'note':'规则分用于采集优先级；数量线索未经统计口径与真实性核验。'}
