"""Three accelerated due cycles in disposable MySQL. No external requests."""
import json
import os
from unittest.mock import patch

import httpx
from sqlalchemy import func, select, update
from check_isolated_mysql import temporary_mysql
import run_updates
from app import academic_service, refresh_service
from app.database import academic_jobs, candidates, discoveries, engine, watches
from app.import_seed import import_seed

FEED = 'academic:crossref'
SOURCE = 'TISI-3026-LICENCE-INDEX'


def exercise():
    import_seed()
    academic_service.save_config('crossref', dict(
        countries=['泰国'], research_directions=['消费需求与偏好'], sort='newest',
        from_year=2025, until_year=2026, use_ai=False, auto_review=False))
    for sid in (FEED, SOURCE):
        refresh_service.ensure_watch(sid)
    requests = []
    seen = set()
    client = httpx.Client

    def reply(req):
        assert req.url.host == 'api.crossref.org'
        requests.append(req.url.params['offset'])
        if len(requests) == 1:
            return httpx.Response(429)
        paper = {'type':'journal-article', 'DOI':'10.1234/test-2025',
                 'title':['Thailand electric vehicle consumer demand study'],
                 'published':{'date-parts':[[2025,6,1]]},
                 'abstract':'Thailand electric vehicle consumer demand and purchasing preferences. ' * 4}
        return httpx.Response(200, json={'message':{'items':[paper]}})

    def page(url):
        return ('Original text ' if phase == 1 else 'Updated content ') * 24, url

    with patch.object(httpx, 'Client', lambda **kw: client(transport=httpx.MockTransport(reply), **kw)), \
         patch.object(refresh_service, 'fetch_text', page):
        for phase, expected in enumerate([
                {SOURCE:'baseline', FEED:'failed'},
                {SOURCE:'candidate', FEED:'completed'},
                {SOURCE:'unchanged', FEED:'completed'}], 1):
            with engine().begin() as db:
                db.execute(update(watches).where(watches.c.source_id.in_([FEED,SOURCE]))
                           .values(enabled=1, next_due=0, interval_hours=24))
            print('cycle', phase, flush=True)
            assert run_updates.run_cycle() == expected
            assert run_updates.run_cycle() == {}, 'repeated before due'
            with engine().connect() as db:
                # MySQL FLOAT timestamps may tie across fast cycles. Match by ID.
                jobs = {r.id:r.body for r in db.execute(select(academic_jobs.c.id, academic_jobs.c.body))}
                assert len(jobs) == phase
                new_id, = jobs.keys() - seen
                seen.add(new_id)
                last = json.loads(jobs[new_id])
                if phase == 1:
                    assert 'CROSSREF_RATE_LIMITED_RETRY_LATER' in last['notes']
                assert last['counts']['added'] == int(phase==2)
                assert last['counts']['duplicates'] == int(phase==3)
                assert last['counts']['ai_attempts'] == 0
                for table in (candidates, discoveries):
                    assert db.scalar(select(func.count()).select_from(table)) == int(phase>1)
                assert all(w.lease_until==0 and w.next_due>w.last_checked
                           for w in db.execute(select(watches)))
                print('immediate repeat empty;', last['counts'], last['notes'], flush=True)
    assert requests == ['0','0','0']
    print('PASS first page each cycle; one document candidate, one paper, no duplicates')


if __name__ == '__main__':
    with temporary_mysql() as url, patch.dict(os.environ, APP_TEST_SQLITE_URL=url,
            LLM_ENABLED='0', TRUST_V5='0', TRUST_PAGES='0'):
        if engine().url.database != 'yh_test' or not engine().url.query.get('unix_socket'):
            raise RuntimeError('Expected disposable MySQL')
        try:
            exercise()
        finally:
            engine().dispose()
