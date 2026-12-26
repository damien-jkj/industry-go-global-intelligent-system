"""F5 isolated model smoke test. No provider requests unless explicitly enabled."""
import argparse
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
CASES = ('qa', 'decision', 'fleet', 'service')
ENDPOINT = 'https://api.deepseek.com'
OUTPUT_LIMIT = {'qa': 3200, 'decision': 3200, 'fleet': 1500, 'service': 1500}
INPUT_CHARS = 32000


def fixture(payload):
    if 'target_evidence' in payload:
        source = payload['target_evidence'][0]
        return dict(direct_answers=[dict(text='模拟回答，仅检查证据编号。', source_ids=[source['id']])],
                    analogies=[], gaps=[])
    sections = {name: dict(text='请核对本地市场资料。', ref=ids[0])
                for name, ids in payload['sections'].items()}
    note = payload['enterprise']['business_note']
    sections['business_fit'].update(anchor=note, text=(
        '先确认维修服务覆盖，再确定试销范围。' if '售后' in note else '先核对车队采购周期。'))
    return sections


class Meter:
    """Enforce one upstream attempt per approved case, including truncation retries."""
    def __init__(self, cases, live, send):
        self.cases, self.live, self.send = cases, live, send
        self.current = None
        self.entries = {}

    def post(self, url, **kwargs):
        case = self.current
        if case not in self.cases or case in self.entries:
            raise RuntimeError('REQUEST_LIMIT')
        request = kwargs['json']
        messages = request['messages']
        size = sum(len(m['content']) for m in messages)
        record = self.entries[case] = dict(input_chars=size, sent=False)
        if size > INPUT_CHARS or url != ENDPOINT+'/chat/completions':
            raise RuntimeError('UNEXPECTED_INPUT_OR_ENDPOINT')
        payload = json.loads(messages[-1]['content'])
        if case in ('qa','decision') and not payload.get('target_evidence'):
            raise RuntimeError('NO_TARGET_EVIDENCE')
        if case in ('qa','decision'):
            record['retrieved_ids'] = [r['id'] for r in payload['target_evidence']]
            record['sales_series'] = [r['id'] for r in payload['target_evidence'] if
                {('2024',80400),('2025',138000)}.issubset({
                    (str(o.get('period')),o.get('value')) for o in r.get('observations',[])
                    if o.get('metric')=='电动乘用车销量' and o.get('unit')=='辆'
                    and o.get('basis')=='统计值'})]
            if case=='qa' and not record['sales_series']:
                raise RuntimeError('MISSING_SALES_SERIES')
        if case in ('fleet','service') and set(payload['enterprise']) != {'business_note'}:
            raise RuntimeError('UNEXPECTED_ENTERPRISE_FIELDS')
        if not self.live:
            content = json.dumps(fixture(payload), ensure_ascii=False)
            return httpx.Response(200, request=httpx.Request('POST',url),
                json={'choices':[{'finish_reason':'stop','message':{'content':content}}]})
        request['max_tokens'] = OUTPUT_LIMIT[case]
        record['output_limit'] = request['max_tokens']
        record['sent'] = True
        response = self.send(url, **kwargs)
        record['http'] = response.status_code
        if response.is_success:
            result = response.json()
            usage = result.get('usage') or {}
            record['usage'] = {k:usage.get(k) for k in ('prompt_tokens','completion_tokens','total_tokens')}
            record['model'] = result.get('model')
            record['finish'] = result['choices'][0].get('finish_reason')
        return response


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def run(client, meter, audit):
    def post(path, **data):
        res = client.post('/api/'+path, json=data)
        if not res.is_success:
            detail = res.json().get('detail')
            code = detail.get('code') if isinstance(detail,dict) else None
            if code=='MODEL_EVIDENCE_INVALID':
                audit['validation'] = {k:detail.get(k) for k in ('reason','section','missing','unexpected_count')}
            raise RuntimeError(code or 'API_'+str(res.status_code))
        return res.json()

    login = post('auth/login',account='enterprise',password='Demo123!')
    client.headers['Authorization'] = 'Bearer '+login['token']
    scope = dict(country='泰国',industry='新能源汽车',review_mode='explore')
    scan = post('decision/scan',countries=['泰国'],industry=scope['industry'],review_mode='explore')
    first = None
    for case in meter.cases:
        audit['stage'] = case
        meter.current = case
        start = time.monotonic()
        if case in ('qa','decision'):
            if case == 'qa':
                answer = post('qa',**scope,question='泰国电动乘用车市场 2024 至 2025 年的销量趋势如何？请注明统计年份与数据口径。')
            else:
                answer = post('decision/analyze',**scope,focus='曼谷通勤市场',
                              scan_revision=scan['markets'][0]['scan_revision'])['analysis']
            require(answer['model_used'] and answer['status']=='answered' and answer['evidence'],
                    'NO_CITED_ANSWER')
            if case=='qa':
                cited = {r['id'] for r in answer['evidence']}
                audit['sales_series_cited'] = bool(cited.intersection(meter.entries[case]['sales_series']))
            review = dict(answer=answer['answer'], gaps=answer['gaps'],direct_answers=answer['direct_answers'],
                          sources=[{k:r.get(k) for k in ('id','version','title','url','reviewStatus')}
                                   for r in answer['evidence']])
        else:
            fields = dict(country='泰国',product_type='vehicle',market_year=2025,review_mode='explore',
                          import_month='2027-01',currency='THB',business_note='拟向曼谷车队试销')
            if first:
                fields.update(series=first['series'],base_version=1,business_note='拟向曼谷车队试销，尚无当地售后伙伴')
            report = post('reports',**fields)
            path = f"reports/{report['series']}/{report['version']}/analysis"
            response = post(path,confirmed=True,include_note=True)
            require(response['state']=='ready','NO_ANALYSIS')
            saved = client.get('/api/'+path).json()
            require(saved==response,'CACHE_MISMATCH')
            analysis = response['analysis']
            require(analysis['shared']==['business_note'] and analysis['version']==report['version'],
                    'BAD_VERSION_OR_SHARING')
            review = dict(sections=analysis['sections'], evidence=analysis['evidence'],
                          normalized=analysis.get('normalized', []))
            if first:
                require(first['metrics']==report['metrics'] and first['screening']==report['screening'],
                        'FACTS_CHANGED')
                audit['business_text_changed'] = (review['sections']['business_fit']['text'] !=
                    audit['reviews']['fleet']['sections']['business_fit']['text'])
            first = report
        meter.entries[case]['seconds'] = round(time.monotonic()-start,2)
        audit['reviews'][case] = review
    audit['stage'] = 'complete'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',choices=['qa','decision','fleet','reports','all'],help='Run only selected paid cases')
    args = parser.parse_args()
    cases = {'qa': CASES[:1], 'decision': CASES[1:2], 'fleet': CASES[2:3], 'reports': CASES[2:]}.get(args.live, CASES)
    env = dict(APP_DEMO_ACCOUNTS='1',LLM_ENABLED='1',TRUST_V5='0',TRUST_PAGES='0',LLM_BASE_URL=ENDPOINT)
    if args.live:
        if not all(os.getenv(k,'').strip() for k in ('DEEPSEEK_API_KEY','LLM_MODEL')):
            parser.error('Live mode requires DEEPSEEK_API_KEY and LLM_MODEL')
        if os.getenv('LLM_BASE_URL',ENDPOINT).rstrip('/')!=ENDPOINT:
            parser.error('Only the default DeepSeek endpoint is supported')
    else:
        env.update(DEEPSEEK_API_KEY='fixture-only',LLM_MODEL='offline-fixture')
    meter = Meter(cases, bool(args.live), httpx.post)
    audit = dict(mode=args.live or 'offline', stage='setup', attempts=meter.entries,
                 reviews={}, quality='unrated', output_limits={k:OUTPUT_LIMIT[k] for k in cases})
    with tempfile.TemporaryDirectory() as tmp:
        env['APP_TEST_SQLITE_URL']='sqlite:///'+str(Path(tmp)/'workflow.db')
        with patch.dict(os.environ,env), patch.object(httpx,'post',meter.post):
            from app.main import app
            from app.database import engine
            from app.import_seed import import_seed
            from scripts.sync_report_snapshots import sync
            try:
                require(engine().url.database==str(Path(tmp)/'workflow.db'),'WRONG_DATABASE')
                import_seed()
                sync(True)
                with TestClient(app) as client:
                    run(client,meter,audit)
            except RuntimeError as exc:
                record = meter.entries.get(audit['stage'], {})
                audit['failure'] = ('MODEL_OUTPUT_TRUNCATED' if record.get('finish')=='length'
                                    else str(exc) if str(exc).replace('_','').isalnum() else 'FAILED')
            finally:
                engine().dispose()
    audit['provider_requests'] = sum(e['sent'] for e in meter.entries.values())
    print(json.dumps(audit,ensure_ascii=False,indent=2))
    return int(audit['stage']!='complete')


if __name__=='__main__':
    sys.exit(main())
