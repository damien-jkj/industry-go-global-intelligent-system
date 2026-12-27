"""Offline TF-IDF nearest-centroid prioritisation. Never a publication decision."""
import json
import math
import random
import re
import sys
from collections import Counter
from functools import lru_cache
from pathlib import Path

MODEL=Path(__file__).resolve().parents[1]/'data'/'paper_rank.json'


def terms(title):
    words=re.findall(r"[a-z]{3,}|[\u4e00-\u9fff]", title.casefold())
    return set(words+[a+' '+b for a,b in zip(words,words[1:])])


def norm(v):
    size=math.sqrt(sum(x*x for x in v.values())) or 1
    return {k:x/size for k,x in v.items()}


def fit(rows):
    freq=Counter(t for title,y in rows for t in terms(title))
    idf={t:1+math.log((1+len(rows))/(1+n)) for t,n in freq.items() if n>=2}
    centers=[Counter(),Counter()]
    for title,y in rows:
        centers[y].update(norm({t:idf[t] for t in terms(title) if t in idf}))
    a,b=map(norm,centers)
    return {t:[round(idf[t],6),round(b.get(t,0)-a.get(t,0),6)] for t in sorted(idf)}


def predict(title,model):
    v=norm({t:model[t][0] for t in terms(title) if t in model})
    return sum(x*model[t][1] for t,x in v.items())


def train(samples,source):
    unique={}
    for title,y in samples:
        key=' '.join(title.lower().split())
        if type(y)!=int or y not in (0,1) or not key or unique.get(key,y)!=y:
            raise ValueError('检查题名及冲突标签')
        unique[key]=y
    train_rows,test=[],[]
    for label in (0,1):
        group=sorted((t,y) for t,y in unique.items() if y==label)
        if len(group)<5:raise ValueError('每类至少需要 5 篇不同论文')
        random.Random(42).shuffle(group)
        n=max(1,len(group)//5)
        test.extend(group[:n])
        train_rows.extend(group[n:])
    model=fit(train_rows)
    if not model:raise ValueError('insufficient shared vocabulary')
    stats={}
    for label in (0,1):
        scores=[int(predict(t,model)>0)==y for t,y in test if label==y]
        stats[str(label)]=[sum(scores),len(scores)]
    result=dict(source=source,training=len(train_rows),holdoutCorrectTotal=stats)
    print(result)
    tmp=MODEL.with_suffix('.tmp')
    tmp.write_text(json.dumps(dict(**result,weights=model),ensure_ascii=False),'utf8')
    tmp.replace(MODEL)


@lru_cache(maxsize=1)
def load_model():
    try:return json.loads(MODEL.read_text('utf8'))['weights']
    except (OSError,ValueError,KeyError):return {}


def prioritize(items):
    model=load_model()
    if model:
        items.sort(key=lambda item:predict(item['title'],model),reverse=True)


if __name__=='__main__':
    rows=[json.loads(line) for line in Path(sys.argv[1]).read_text('utf-8-sig').splitlines() if line.strip()]
    train([(r['title'],r['label']) for r in rows],'manual')
