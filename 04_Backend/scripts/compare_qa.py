"""Run python -m scripts.compare_qa for a dry run. --live sends up to 12 requests."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import time
from unittest.mock import patch

import httpx

from app.qa_service import QA_PROFILES, qa_key
from app.qa_tools import assist
from app.routes import Question

CASES = ['近两年市场规模和销量趋势如何？','泰国纯电小型车市场机会如何？',
         '泰国MG4和AION UT的价格及配置如何比较？','印尼车子怎么上牌，谁能进口？']


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true')
    args=parser.parse_args()
    if args.live and not qa_key():
        raise SystemExit('Missing QA key')
    rows=json.loads((Path(__file__).resolve().parents[1]/'data/sources.json').read_text('utf-8-sig'))
    jobs=[]
    for q in CASES:
        body=Question(country='印度尼西亚' if '印尼' in q else '泰国',question=q,
                      industry='新能源汽车',review_mode='explore' if '上牌' in q else 'standard',strategy='assisted')
        # Build once from public seed records. No API call, model or private database here.
        with patch('app.qa_service.qa_key',return_value='dry'), patch('app.qa_service.model_json') as mock:
            mock.return_value=dict(direct_answers=[],analogies=[],gaps=[])
            assist(body,rows)
            if mock.call_count!=1:raise RuntimeError('Unexpected synthesis count')
            messages=mock.call_args.args[0]
        encoded=json.dumps(messages,ensure_ascii=False).encode()
        if len(encoded)>12000:raise ValueError('Input too large')
        for name in QA_PROFILES:
            jobs.append((body,messages,hashlib.sha256(encoded).hexdigest(),name))
    if not args.live:
        print('Dry run:',len(jobs),'requests prepared, none sent')
        return

    def run(job):
        body,messages,digest,name=job
        model,thinking,cap=QA_PROFILES[name]
        payload=dict(model=model,messages=messages,thinking=dict(type=thinking),
                     max_tokens=cap,response_format=dict(type='json_object'),stream=False)
        start=time.monotonic()
        record=dict(question=body.question,profile=name,prompt_hash=digest)
        try:
            response=httpx.post('https://api.deepseek.com/chat/completions',
                                headers={'Authorization':'Bearer '+qa_key()},json=payload,timeout=90)
            response.raise_for_status()
            data=response.json()
            record.update(usage={k:data['usage'][k] for k in ('prompt_tokens','completion_tokens')},
                          model=data['model'],finish=data['choices'][0]['finish_reason'])
            return record,body,response
        except (httpx.HTTPError,KeyError,ValueError,IndexError) as exc:
            record['error']=type(exc).__name__
            return record,body,None
        finally:
            record['seconds']=round(time.monotonic()-start,2)

    with ThreadPoolExecutor(max_workers=3) as pool:
        responses=list(pool.map(run,jobs))
    for record,body,response in responses:
        if response is not None:
            with patch.dict(os.environ,QA_PROFILE=record['profile']),patch('app.qa_service.httpx.post',return_value=response):
                result=assist(body,rows)
            record.update(accepted=result['model_used'],answer=result.get('answer'),notice=result.get('notice'),
                          gaps=result.get('gaps'),sources=[r['id'] for r in result['evidence']])
        print(json.dumps(record,ensure_ascii=False),flush=True)


if __name__=='__main__':
    main()
