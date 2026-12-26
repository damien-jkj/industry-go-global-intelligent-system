"""Monthly one-step backtest. NumPy only. No network or database needed."""
import hashlib,json
from pathlib import Path
import numpy as np

def train(path):
    content=path.read_bytes()
    rows=json.loads(content)['rows']
    months=[str(y*100+m) for y in range(2023,2026) for m in range(1,13)]
    lookup={(c,p):a for c,p,k,a,_,_ in rows if len(p)==6 and k==0}
    if set(months)-{p for c,p in lookup}:
        raise ValueError('Missing monthly source files')
    codes=sorted({c for c,p in lookup})
    series=np.array([[lookup.get((c,p),np.nan) for p in months] for c in codes])
    # Scaling uses only the preceding 12 months, never the target.
    def sample(t):
        a=series[:,t-12:t]
        scale=a.mean(axis=1)
        x=np.column_stack([a[:,-1],a[:,-2],a[:,-3],a[:,0],a[:,-6:].mean(axis=1),scale])
        return x/np.maximum(scale[:,None],1),scale
    history=[]
    tests=[]
    for t in range(12,37):
        x,scale=sample(t)
        if t>=24:
            prev=np.vstack(history)
            features=prev[:,:-1]
            weights=np.linalg.solve(features.T@features+np.eye(x.shape[1])*10,features.T@prev[:,-1])
            pred=np.column_stack([x[:,0],x[:,3],x[:,:3].mean(axis=1),np.maximum(x@weights,0)])*scale[:,None]
            if t<36:tests.append(pred)
        if t<36:
            y=series[:,t]
            mask=np.isfinite(x).all(axis=1)&np.isfinite(y)&(scale>=100000)
            history.append(np.column_stack([x[mask],np.minimum(5,y[mask]/scale[mask])]))
    errors=np.abs(np.stack(tests,axis=1)-series[:,24:,None])
    names=['上月值','去年同月','三月均值','跨市场岭回归']
    report={}
    for i,code in enumerate(codes):
        if not np.isfinite(errors[i]).all() or scale[i]<100000:continue
        valid=series[i,24:30].sum()
        hold=series[i,30:].sum()
        if min(valid,hold)<=0:continue
        winner=int(errors[i,:6].sum(axis=0).argmin())
        report[code]=dict(model=names[winner],forecast=round(float(pred[i,winner])),
                          wape=round(float(errors[i,6:,winner].sum()/hold*100),2),
                          baseline=round(float(errors[i,6:,0].sum()/hold*100),2))
    print('Markets:',len(report),'Ridge selected:',sum(r['model']==names[-1] for r in report.values()))
    return dict(version=hashlib.sha256(content).hexdigest(),period='2026-01',markets=report)

if __name__=='__main__':
    folder=Path(__file__).resolve().parents[1]/'data'
    result=train(folder/'trade_detail.json')
    (folder/'trade_forecast.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
