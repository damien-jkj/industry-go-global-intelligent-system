import json

from sqlalchemy import insert, select

from app import statistics_agent as agent
from app.database import engine, metadata, revisions, sources


def test_refresh_reports_disagreement_even_when_one_stored_value_matches():
    metadata.create_all(engine())
    metric, unit, _ = agent.FIELDS[0]
    with engine().begin() as conn:
        for source_id, value in [('seed-a', 80400), ('seed-b', 80800)]:
            record = {
                'country': '泰国',
                'industry': '新能源汽车',
                'originalPublisher': '国际能源署 IEA',
                'observations': [
                    {'metric': metric, 'unit': unit, 'period': '2024', 'value': value, 'basis': '统计值'}
                ],
            }
            conn.execute(insert(sources).values(id=source_id, version=1, body=json.dumps(record)))

    result = agent.save(0, {('THA', '2024'): 80400}, ['泰国'], 'test')

    assert result['added'] == result['skipped'] == 0
    assert len(result['conflicts']) == 1
    assert all(value in result['conflicts'][0] for value in ('80400', '80800'))
    with engine().connect() as conn:
        stored = conn.execute(select(sources.c.body)).scalars().all()
        assert sorted(json.loads(body)['observations'][0]['value'] for body in stored) == [80400, 80800]
        assert conn.execute(select(revisions)).all() == []
