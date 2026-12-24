"""Run python -m app.review_validation export DIR, then evaluate DIR."""
import argparse
import json
import random
from pathlib import Path


def export(folder, limit):
    from sqlalchemy import select
    from .database import engine, discoveries
    from .academic_review import VERSION
    samples=[]
    with engine().connect() as conn:
        for row in conn.execute(select(discoveries).where(discoveries.c.feed_id.like('academic:%'))).mappings():
            r=json.loads(row['record'])
            a=r.get('aiReview') or {}
            if a.get('algorithm')!=VERSION or not a.get('model_used') or a.get('score') is None:
                continue
            paper=dict(id=row['url_key'],title=r['title'],url=row['url'],research=r.get('research'),
                       countries=r.get('countries'),abstract=row['body_text'],summary=a.get('summary'),label=None)
            pred=dict(id=row['url_key'],decision=a['decision'],score=a['score'],raw=a.get('raw_score'),
                      version=VERSION,model=a.get('model'),reason=a.get('reason'))
            samples.append((paper,pred))
    if not samples or limit<1:
        raise SystemExit('没有可评估的当前版本模型评分或样本量无效')
    random.Random(42).shuffle(samples)
    folder.mkdir(parents=True,exist_ok=False)
    for i,name in enumerate(['blind.json','predictions.json']):
        (folder/name).write_text(json.dumps([s[i] for s in samples[:limit]],ensure_ascii=False,indent=2),'utf8')
    print('样本数',min(limit,len(samples)),'仅将 blind.json 交给复核人，label 填 1 可直接入库，0 需人工处理')


def metrics(labels,predictions):
    truth={x['id']:x['label'] for x in labels}
    if (not truth or len(truth)!=len(labels) or len(truth)!=len(predictions)
            or set(truth)!={p['id'] for p in predictions}
            or any(type(y)!=int or y not in (0,1) for y in truth.values())):
        raise ValueError('样本缺失、重复或标签未填完')
    counts=dict(TP=0,FP=0,TN=0,FN=0)
    errors=[]
    for p in predictions:
        auto=p['decision']=='auto_publish'
        correct=auto==bool(truth[p['id']])
        counts[('T' if correct else 'F')+('P' if auto else 'N')]+=1
        if not correct:
            errors.append(p['id'])
    tp,fp,tn,fn=counts.values()
    def ratio(a,b):
        return round(a/b,4) if b else None
    return dict(**counts,precision=ratio(tp,tp+fp),recall=ratio(tp,tp+fn),
                F1=ratio(2*tp,2*tp+fp+fn),accuracy=ratio(tp+tn,len(labels)),errors=errors)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['export','evaluate'])
    parser.add_argument('folder',type=Path)
    parser.add_argument('--limit',type=int,default=100)
    args=parser.parse_args()
    if args.mode=='export':
        export(args.folder,args.limit)
    else:
        print(json.dumps(metrics(*(json.loads((args.folder/name).read_text('utf-8-sig'))
                                   for name in ('blind.json','predictions.json'))),indent=2))

