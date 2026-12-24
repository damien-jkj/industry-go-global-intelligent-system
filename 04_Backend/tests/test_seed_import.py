from pathlib import Path
import json
SEED_TOTAL=sum(r['industry']=='新能源汽车' for r in json.loads((Path(__file__).resolve().parents[1]/'data/sources.json').read_text(encoding='utf-8-sig')))
import json
from app.database import engine,metadata
from app.import_seed import import_seed
from sqlalchemy import select,update,delete

def test_incremental_import_preserves_review_and_version():
    assert import_seed()['added']==SEED_TOTAL
    e=engine();s=metadata.tables['sources'];v=metadata.tables['revisions']
    with e.begin() as c:
        rows=c.execute(select(s)).mappings().all();keep=rows[0];removed=rows[-1]
        body=json.loads(keep['body']);body['summary']='Reviewed custom text'
        c.execute(update(s).where(s.c.id==keep['id']).values(body=json.dumps(body),version=2))
        c.execute(delete(v).where(v.c.id==removed['id']));c.execute(delete(s).where(s.c.id==removed['id']))
    assert import_seed()=={'added':1,'skipped':SEED_TOTAL-1,'seed_total':SEED_TOTAL}
    assert import_seed()['added']==0
    with e.connect() as c:
        row=c.execute(select(s).where(s.c.id==keep['id'])).mappings().one()
        assert row['version']==2 and json.loads(row['body'])['summary']=='Reviewed custom text'

def test_global_combinations_and_unique_sources():
    import_seed()
    with engine().connect() as c:rows=[json.loads(r) for r in c.execute(select(metadata.tables['sources'].c.body)).scalars()]
    from app.markets import ISO
    assert {r['country'] for r in rows if not r.get('applicableCountries')}==set(ISO.values())
    points=[(r['country'],o['metric'],o['period']) for r in rows if r['publisher']=='Our World in Data' for o in r['observations']]
    assert len(set(points))==len(points)>=2738
    assert len({r['id'] for r in rows})==SEED_TOTAL
    assert all(r['url'].startswith('https://') for r in rows)
