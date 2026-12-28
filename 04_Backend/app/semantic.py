"""Optional CPU-only evidence discovery; never downloads or generates answers."""
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path
from threading import Lock
import hashlib
import importlib.util
import logging
import re

from scripts.setup_semantic import CACHE, FILES, digest

LOCK=Lock()
LOG=logging.getLogger(__name__)
MAX_DOCS=512
MIN_SCORE=0.52


def installed():
    return (all((CACHE/Path(name).name).is_file() for name in FILES)
            and all(importlib.util.find_spec(module) for module in ('tokenizers','onnxruntime','numpy')))


class MiniLM:
    def __init__(self):
        import onnxruntime as ort
        ort.disable_telemetry_events()
        from tokenizers import Tokenizer
        for name,expected in FILES.items():
            if digest(CACHE/Path(name).name)!=expected:
                raise ValueError('Invalid model files')
        opts=ort.SessionOptions()
        opts.intra_op_num_threads=2
        opts.inter_op_num_threads=1
        self.session=ort.InferenceSession(str(CACHE/'model_quantized.onnx'),opts,
                                          providers=['CPUExecutionProvider'])
        self.inputs={x.name for x in self.session.get_inputs()}
        self.tokenizer=Tokenizer.from_file(str(CACHE/'tokenizer.json'))
        self.tokenizer.enable_truncation(max_length=128)
        self.tokenizer.enable_padding(pad_id=self.tokenizer.token_to_id('<pad>') or 0)
        self.docs=OrderedDict()

    def encode(self,texts):
        import numpy as np
        batch=self.tokenizer.encode_batch(texts)
        ids=np.asarray([x.ids for x in batch],dtype=np.int64)
        mask=np.asarray([x.attention_mask for x in batch],dtype=np.int64)
        args={'input_ids':ids,'attention_mask':mask,'token_type_ids':np.zeros_like(ids)}
        hidden=self.session.run(None,{k:args[k] for k in self.inputs})[0]
        pooled=(hidden*mask[:,:,None]).sum(1)/mask.sum(1,keepdims=True).clip(min=1)
        return (pooled/np.linalg.norm(pooled,axis=1,keepdims=True).clip(min=1e-9)).astype('float32')

    def scores(self,query,texts):
        import numpy as np
        # Cache only document vectors, keyed by the exact admitted text. Never cache questions.
        keys=[hashlib.sha256(t.encode()).digest() for t in texts]
        vectors=[self.docs.get(k) for k in keys]
        missing=[i for i,v in enumerate(vectors) if v is None]
        for start in range(0,len(missing),8):
            part=missing[start:start+8]
            for i,vec in zip(part,self.encode([texts[j] for j in part])):
                self.docs[keys[i]]=vectors[i]=vec.copy()
                if len(self.docs)>MAX_DOCS:self.docs.popitem(last=False)
        return (np.stack(vectors)@self.encode([query])[0]).tolist()


@lru_cache(maxsize=1)
def encoder():
    return MiniLM()


def suggests_sales_share(query):
    """Disambiguate an implicit new-car mix from volumes. Never select a value."""
    if not re.search(r'新车(?:市场)?(?:里|中|当中|里面|之中)',query) or not re.search(r'电动|新能源|电车',query):
        return False
    if re.search(r'\d{6,}|二手|摩托|零部件|货车|保值|售价|价格|补贴|品牌|充电|成本|故障|质量',query):
        return False
    # Compare the meaning to both metrics. Do not infer an indicator on a close match.
    share=['新车里电动车占多大比例？','卖出的新车中，有多少是电动汽车？','新车当中电动车多不多？']
    other=['电动汽车一年卖了多少辆？','卖出多少辆新车？','电动车的新车销量是多少？','电动汽车保有量是多少？']
    try:
        if not installed():return False
        with LOCK:
            scores=encoder().scores(query,share+other)
        best=max(scores[:len(share)])
        return best>=0.72 and best>=max(scores[len(share):])+0.06
    except Exception as exc:
        LOG.warning('Metric disambiguation unavailable: %s',type(exc).__name__)
        return False


def terms(text):
    text=text.casefold()
    words=set(re.findall(r'[a-z0-9]{3,}',text))
    for span in re.findall(r'[一-鿿]+',text):
        words.update(span[i:i+2] for i in range(len(span)-1))
    return words


def fuse(query,texts,scores):
    """Reciprocal rank fusion. Lexical overlap cannot override the semantic threshold."""
    tokens=terms(query)
    overlap=[len(tokens & terms(t)) for t in texts]
    dense=sorted(range(len(scores)),key=lambda i:-scores[i])
    lexical=sorted((i for i,n in enumerate(overlap) if n),key=lambda i:-overlap[i])
    weights={i:1/(10+rank) for rank,i in enumerate(dense,1)}
    for rank,i in enumerate(lexical,1):
        weights[i]+=0.35/(10+rank)
    return sorted((i for i in dense[:5] if scores[i]>=MIN_SCORE),
                  key=lambda i:(-weights[i],-scores[i]))[:2]


def candidates(query,records):
    # Keep exact identifiers and unsupported products outside fuzzy matching.
    if len(query.strip())<4 or re.search(r'\d{6,}|\bHS\s*\d|二手|摩托|零部件|散件|货车|电池单独',query,re.I):
        return []
    legal=re.search(r'税|法规|许可|认证|准入|tariff|duty|vat\b|origin|customs',query,re.I)
    pool=[r for r in records if r.get('summary') and r.get('url') and
          r.get('kind') in ('业务指引','政策公告','学术研究与行业调查') and
          (not legal or (not r.get('research') and r['kind']!='学术研究与行业调查'))]
    if not pool:return []
    texts=[r['title']+'。'+r['summary'][:400] for r in pool]
    with LOCK:
        scores=encoder().scores(query,texts)
    return [pool[i] for i in fuse(query,texts,scores)]


def supplement(body,q,names,admitted,ids):
    if not getattr(body,'semantic',False) or len(names)!=1:
        return [],'off'
    try:
        if not installed():return [],'unavailable'
        eligible=[r for r in admitted if r['country']==names[0] and r['industry']==body.industry
                  and (not r.get('applicableCountries') or names[0] in r['applicableCountries'])]
        hits=candidates(q,eligible)
        return [r for r in hits if r['id'] not in ids],'hybrid'
    except Exception as exc:
        LOG.warning('Vector search unavailable: %s',type(exc).__name__)
        return [],'unavailable'
