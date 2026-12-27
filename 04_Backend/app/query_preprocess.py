"""Local query preparation. Preserve the user's question; never infer legal facts or dates."""
import re
import unicodedata

VERSION='go-global-query-preprocess-v1'
TOPIC_NAMES=['关税税费','认证标准','标签标识','渠道售后','市场与需求','原产地协定','通关单证','出口贸易','补贴激励','物流仓储','消费者研究','充电基建','本地制造','政策准入']
# Canonical search terms, not factual equivalence of legal or product requirements.
ALIASES=[
 ('BEV',r'(?<![a-z0-9])bev(?![a-z0-9])','纯电动汽车',None),
 ('PHEV',r'(?<![a-z0-9])phev(?![a-z0-9])','插电式混合动力汽车',None),
 ('CBU',r'(?<![a-z0-9])cbu(?![a-z0-9])','整车进口',12),
 ('CKD',r'(?<![a-z0-9])ckd(?![a-z0-9])','全散件组装',12),
 ('SKD',r'(?<![a-z0-9])skd(?![a-z0-9])','半散件组装',12),
 ('FTA',r'(?<![a-z0-9])fta(?![a-z0-9])','自由贸易协定',5),
 ('RCEP',r'(?<![a-z0-9])rcep(?![a-z0-9])','区域全面经济伙伴关系协定',5),
 ('VAT',r'(?<![a-z0-9])vat(?![a-z0-9])','增值税',0),
 ('GMV',r'(?<![a-z0-9])gmv(?![a-z0-9])','商品交易总额',4),
 ('market size',r'(?<![a-z0-9])market\s+size(?![a-z0-9])','市场规模',4),
 ('sales volume',r'(?<![a-z0-9])sales\s+volume(?![a-z0-9])','销量',4),
 ('import duty',r'(?<![a-z0-9])import\s+(?:duty|tariff)(?![a-z0-9])','进口税',0),
 ('charging station',r'(?<![a-z0-9])charging\s+stations?(?![a-z0-9])','充电站',11),
 ('销量',r'卖了|卖出|卖掉|销售量|同比|多少辆','销量',4),
 ('保有量',r'保有量|在用数量','保有量',4),
 ('新车占比',r'新车占比|市占率','份额',4),
 ('供需缺口',r'供需缺口|(?<![a-z0-9])supply\s+gap(?![a-z0-9])','需求 可用供给',4),
]

def has_term(text,term):
    return bool(re.search(r'(?<![a-z0-9])'+re.escape(term)+r'(?![a-z0-9])',text,re.I))

def prepare_question(question,groups):
    original=str(question)
    normalized=unicodedata.normalize('NFKC',original)
    normalized=re.sub(r'[\u200b-\u200f\u202a-\u202e\u2060\ufeff]','',normalized)
    normalized=re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]',' ',normalized)
    normalized=' '.join(normalized.split())
    aliases=[];topic_ids=set();keywords=[]
    for label,pattern,canonical,topic in ALIASES:
        if re.search(pattern,normalized,re.I):
            aliases.append({'term':label,'search_term':canonical})
            keywords.append(canonical)
            if topic is not None:topic_ids.add(topic)
    for i,terms in enumerate(groups):
        hits=[term for term in terms if has_term(normalized,term)]
        if hits:topic_ids.add(i);keywords.extend(hits)
    keywords=list(dict.fromkeys(keywords))[:20]
    topics=[TOPIC_NAMES[i] for i in sorted(topic_ids)]
    # Broad topic anchors let existing deterministic retrieval recognize acronyms.
    anchors=[groups[i][0] for i in sorted(topic_ids)]
    expanded=list(dict.fromkeys([a['search_term'] for a in aliases]+anchors))
    years=list(dict.fromkeys(re.findall(r'(?<!\d)(?:19|20)\d{2}(?!\d)',normalized)))[:8]
    clauses=[part.strip(' ,，:：') for part in re.split(r'[?？;；]+',normalized) if len(part.strip())>2][:6]
    return {'version':VERSION,'normalized_question':normalized,'retrieval_query':' '.join([normalized,*expanded]).strip(),
            'topics':topics,'keywords':keywords,'years':years,'term_expansions':aliases,'clauses':clauses,
            'note':'年份仅从提问提取，不代表资料数据期；术语扩展仅用于检索，不补写用户事实或改变国家行业。'}
