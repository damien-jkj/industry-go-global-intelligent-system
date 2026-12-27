from copy import deepcopy

import pytest

from app import extra_feeds
from app.admission import admit
from app.market_agent import research
from app.store import read_sources
from scripts.sync_report_snapshots import sync


def test_report_sync_and_research():
    rows = read_sources()
    assert sync()[2]['THA', '2025'] == 11900
    assert len(read_sources()) == len(rows)
    assert [b['added'] for b in sync(True).values()] == [2, 2]
    assert [b['skipped'] for b in sync(True).values()] == [2, 2]
    ids = {r['id'] for r in rows}
    added = [r for r in read_sources() if r['id'] not in ids]
    assert len(added) == 4
    assert not admit(added, 'strict')
    assert admit(added, 'explore') == added
    for row in added:
        row['summary'] = '未经验证的叙述'
    clean = admit(added, 'standard')
    assert len(clean) == 4 and '未经验证' not in str(clean)
    assert all(r['admission'] == 'rule' and r['reviewStatus'] == '待人工复核' for r in clean)
    markets = research(clean, ['泰国', '印度尼西亚'], 2025, [50, 50])['markets']
    assert [[m['cells'][k]['value'] for k in (2, 6)] for m in markets] == [
        [11900, 2128862452.022], [4620, 2601601432.518]]


def test_reject_modified_conflicting_or_missing_snapshot(tmp_path, monkeypatch):
    read_sources()
    sync(True)
    row = next(r for r in read_sources() if r['id'] == 'STAT-THA-2-2025-2025')
    for k, v in [('version', 2), ('country', '印度尼西亚'), ('url', 'other'), ('scope', '')]:
        assert not admit([dict(row, **{k:v})], 'standard')
    for k, v in [('period', '2024'), ('coverage', ''), ('unit', '辆'), ('value', 1), ('sourceUrl', 'other')]:
        edited = deepcopy(row)
        edited['observations'][0][k] = v
        assert not admit([edited], 'standard')
    assert not admit([row, dict(edited, id='other', observations=[dict(row['observations'][0], value=1)])], 'standard')
    monkeypatch.setattr(extra_feeds, 'DATA', tmp_path)
    assert not admit([row], 'standard')
    (tmp_path/'iea_ev.csv').write_text('changed')
    assert not admit([row], 'standard')
    with pytest.raises(ValueError):
        sync(True)
