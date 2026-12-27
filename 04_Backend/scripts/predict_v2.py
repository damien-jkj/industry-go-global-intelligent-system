"""Recompute V2 predictions from local model files and verified feature tables."""
from pathlib import Path
import json,sys,hashlib
import pandas as pd
import numpy as np
import lightgbm as lgb
import xgboost as xgb
import catboost as cb

root=Path(sys.argv[1])
models=root/'ev_v2_results'
config=json.loads((models/'settings.json').read_text('utf8'))
data=Path(__file__).resolve().parents[1]/'data'
version=hashlib.sha256((data/'trade_detail.json').read_bytes()).hexdigest()
if version!=config['metadata']['snapshot']:raise ValueError('Snapshot differs from training data')
metrics=pd.read_csv(models/'metrics.csv')
result={'version':version,'tasks':{}}
for name in ['delta','growth','china']:
    spec=config['settings'][name]
    file=root/'dataset'/(spec['kind']+'_predict.csv')
    if hashlib.sha256(file.read_bytes()).hexdigest()!=config['metadata']['files'][file.name][1]:
        raise ValueError(file)
    d=pd.read_csv(file).set_index('iso')
    if not d.index.is_unique or not (d.period==(202512 if name=='china' else 202606)).all():raise ValueError(name)
    X=d[spec['F']]
    gb,rank=[lgb.Booster(model_str=(models/f'{name}_{key}.txt').read_text('utf8')) for key in ('lgb','rank')]
    x=xgb.Booster()
    x.load_model(bytearray((models/f'{name}_xgb.json').read_bytes()))
    cat=cb.CatBoostRegressor()
    cat.load_model(str(models/f'{name}_cat.cbm'))
    scores=pd.DataFrame(dict(rank=rank.predict(X),lgb=gb.predict(X),
        xgb=x.predict(xgb.DMatrix(X)),cat=cat.predict(X)),index=X.index)
    blend=scores.rank(pct=True).mean(axis=1)
    avg=scores[['lgb','xgb','cat']].mean(axis=1)
    old=pd.read_csv(models/f'{name}_forecast.csv').set_index('iso').loc[X.index]
    np.testing.assert_allclose(scores,old[scores.columns],rtol=1e-5,atol=1e-5)
    np.testing.assert_allclose(blend,old.blend)
    shap=gb.predict(X,pred_contrib=True)
    np.testing.assert_allclose(shap.sum(axis=1),scores.lgb,atol=1e-5)
    rows={}
    for i,c in enumerate(X.index):
        base=float(d.loc[c,'cn_m' if name=='china' else 'size_m'])
        scale=1 if name=='growth' else 1e6
        drivers=sorted(zip(X.columns,shap[i,:-1]),key=lambda a:-abs(a[1]))[:3]
        rows[c]=dict(value=float(avg[c]*scale),base=base*1e6,score=round(100*blend[c],1),
                     drivers=[[k,float(v*scale)] for k,v in drivers],lgb=float(scores.lgb[c]*scale))
    m=metrics[(metrics.target==name)&(metrics.method=='blend')].iloc[0]
    result['tasks'][name]=dict(rows=rows,n=int(m.n),hit=float(m.hit),ndcg=round(m.ndcg,3))
    print(name,len(rows))
target=data/'trade_v2.json'
tmp=target.with_suffix('.tmp')
tmp.write_text(json.dumps(result,allow_nan=False,separators=(',',':')),'utf8')
tmp.replace(target)
