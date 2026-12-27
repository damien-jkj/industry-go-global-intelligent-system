from sqlalchemy import select, update

from app import academic_service as svc
from app.database import academic_review_events, discoveries, engine, watches

from test_academic import paper, settings


def test_scheduled_newest_refreshes_first_page_and_preserves_manual_offset(monkeypatch):
    monkeypatch.setattr(svc.time, 'sleep', lambda _: None)
    svc.save_config('crossref', settings(
        sort='newest', research_directions=['消费需求与偏好'],
        require_abstract=False, use_ai=True,
    ))
    pages = []
    first_page = [paper(1)]

    def fetch(provider, query, params, index):
        pages.append(index)
        return list(first_page) if index == 0 else [paper(4)], False

    monkeypatch.setattr(svc, 'request_page', fetch)
    manual_job = svc.create_job('crossref', 'admin')
    assert svc.run_job(manual_job)['counts']['added'] == 1

    newest = paper(3, abstract=False)
    newest['title'] = 'Thailand electric vehicle consumer demand research'
    first_page.insert(0, newest)

    for added, duplicates in [(1, 1), (0, 2)]:
        with engine().begin() as connection:
            connection.execute(update(watches).where(
                watches.c.source_id == 'academic:crossref',
            ).values(enabled=1, next_due=0))
        job = svc.create_job('crossref', 'scheduler', scheduled=True)
        outcome = svc.run_job(job)
        assert outcome['status'] == 'completed'
        assert outcome['counts']['added'] == added
        assert outcome['counts']['duplicates'] == duplicates
        assert outcome['counts']['metadata_only'] == added
        assert outcome['counts']['ai_used'] == 0

    assert svc.run_job(svc.create_job('crossref', 'admin'))['counts']['added'] == 1
    assert pages == [0, 0, 0, 1]
    with engine().connect() as connection:
        assert not connection.execute(select(academic_review_events)).first()
        candidates = connection.execute(select(discoveries)).mappings().all()
    assert len(candidates) == 3
    assert all(row['status'] == 'pending' and not row['summary'] and not row['model_used']
               for row in candidates)
