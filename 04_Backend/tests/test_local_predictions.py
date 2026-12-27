from app.trade_research import local_predictions,snapshot

def test_local_projections_guard():
    version=snapshot()[0]
    items=[{'code':'DEU'}]
    assert local_predictions(2024,version,items) is None
    assert local_predictions(2025,'stale',items) is None
    tasks=local_predictions(2025,version,items)
    assert set(tasks)=={'delta','growth','china'}
    for task in tasks.values():
        assert list(task['rows'])==['DEU']
        assert len(task['rows']['DEU']['drivers'])==3
        assert 0<task['rows']['DEU']['score']<=100
