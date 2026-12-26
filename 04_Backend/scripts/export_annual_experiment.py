"""Run with an extracted ev_results directory. Redirect UTF-8 stdout to annualExperiment.json."""
import json,csv,pathlib,hashlib,math,sys
src=pathlib.Path(sys.argv[1])
def rows(name):
    with (src/name).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))
info=json.loads((src/'model_info.json').read_text('utf8'))
version=info['dataset']['snapshot_sha256']
key=info['candidate']
lgb=next(k for k in info['models'] if k.startswith('lgb_'))
metrics={r['method']:{k:float(r[k]) for k in ['hit','ndcg','rho']} for r in rows('test_metrics.csv') if r['method'] in ['size',lgb]}
attrs={r['iso']:r for r in rows('lightgbm_shap.csv')}
markets={}
for r in rows('forecast_2026.csv'):
    code=r['iso']
    a=attrs[code]
    values={k:float(a[k]) for k in info['dataset']['features']}
    y=float(r[lgb])
    if not math.isclose(sum(values.values())+float(a['base_m']),y,abs_tol=1e-4) or code in markets or r['target_year']!='2026':
        raise ValueError(code)
    markets[code]=dict(delta=round(y*1e6),drivers=[[k,round(v*1e6)] for k,v in sorted(values.items(),key=lambda x:-abs(x[1]))[:3]])
print(json.dumps(dict(version=version,model=lgb,metrics=metrics,markets=markets),allow_nan=False,indent=1))
