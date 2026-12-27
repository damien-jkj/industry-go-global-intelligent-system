"""Run offline from 04_Backend via python -m scripts.eval_semantic. No model API."""
import json
from pathlib import Path
from statistics import median
from time import perf_counter
from app.routes import Question
from app.qa_tools import quick_answer
from app.semantic import installed

ROOT=Path(__file__).resolve().parents[1]


def run():
    if not installed():raise RuntimeError('Install optional dependencies and run scripts/setup_semantic.py')
    cases=json.loads((ROOT/'tests/fixtures/retrieval_holdout.json').read_text())
    rows=json.loads((ROOT/'data/sources.json').read_text('utf-8-sig'))
    out={}
    for hybrid in [False,True]:
        times=[];details=[];hits=0;found=0;false=0;total=0;positive=0
        for country,text,truth in cases:
            request=Question(country=country,industry='新能源汽车',strategy='lookup',semantic=hybrid,
                             question=text,review_mode='explore')
            start=perf_counter()
            result=quick_answer(request,rows)
            times.append((perf_counter()-start)*1000)
            if hybrid and result['query_preprocessing']['semantic_status']=='unavailable':
                raise RuntimeError('Semantic engine unavailable')
            ids=[r['id'] for r in result['evidence']+result['related']][:3]
            relevant=set(ids)&set(truth)
            if truth:
                hits+=int(bool(relevant));found+=len(relevant);total+=len(truth);positive+=1
            elif ids:false+=1
            details.append(dict(question=text,expected=truth,retrieved=ids))
        out['hybrid' if hybrid else 'rules']=dict(
            hit_at_3=hits,positive_cases=positive,found_at_3=found,expected=total,
            negative_with_results=false,negative_cases=len(cases)-positive,
            first_ms=round(times[0],1),median_ms=round(median(times[1:]),1),details=details)
    print(json.dumps(out,ensure_ascii=False,indent=2))


if __name__=='__main__':
    run()
