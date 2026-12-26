"""Rolling evaluation on revised annual observations, with no future features."""
from math import log2
from statistics import mean, correlation
from fastapi import Depends
from .trade_research import Plan, evaluate, load, router, current_user

def metrics(order, truth, k):
    # Keep missing outcomes out of the measured universe, disclose losses.
    order = [c for c in order if c in truth]
    ideal = sorted(truth, key=lambda c: (-truth[c], c))
    pos = {c:i for i,c in enumerate(ideal)}
    def dcg(seq):
        return sum((len(pos)-pos[c])/log2(i+2) for i,c in enumerate(seq[:k]))
    return dict(hit=len(set(order[:k]) & set(ideal[:k]))/k,
                ndcg=dcg(order)/dcg(ideal),
                rho=correlation(range(len(order)), [pos[c] for c in order]))


@router.post('/trade/benchmark')
def benchmark(plan:Plan, user=Depends(current_user)):
    version,_,names,index=load()
    folds=[]
    for year in range(2020,plan.year):
        orders=evaluate(plan.model_copy(update={'year':year}),index,names,compare=True)
        pool=orders['规模']
        positions={c:i for i,c in enumerate(orders['当前偏好'])}
        size={c:i for i,c in enumerate(pool)}
        orders['规模与偏好融合（实验）']=sorted(positions,key=lambda c:(2*size[c]+positions[c],c))
        truth={}
        for code in pool:
            future=index.get((code,str(year+1)),{}).get(0)
            if future:
                truth[code]=future[0]-index[code,str(year)][0][0]
        scores={}
        if len(truth)>plan.limit and all(len(v)==len(pool) for v in orders.values()):
            scores={label:metrics(order,truth,plan.limit) for label,order in orders.items()}
        folds.append(dict(year=year,eligible=len(pool),observed=len(truth),scores=scores))
    valid=[f['scores'] for f in folds if f['scores']]
    avg={label:{m:round(mean(row[label][m] for row in valid),3) for m in ('hit','ndcg','rho')}
         for label in (valid[0] if valid else {})}
    return dict(version=version,folds=folds,average=avg,count=len(valid))
