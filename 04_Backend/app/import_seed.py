"""Add missing bundled evidence only; never overwrite reviewed database records."""
import json,time
from pathlib import Path
from .database import engine,metadata
from .scope import in_scope
from sqlalchemy import select

def import_seed():
    from .tariff_monitor import seed_observations
    rows=json.loads((Path(__file__).resolve().parents[1]/'data'/'sources.json').read_text(encoding='utf-8-sig'))
    rows=[r for r in rows if in_scope(r)]
    if len({r['id'] for r in rows})!=len(rows):raise ValueError('Duplicate seed IDs')
    e=engine();metadata.create_all(e)
    with e.begin() as c:
        if e.dialect.name=='mysql':
            # Serialize additive imports across processes, release at transaction end.
            c.exec_driver_sql('SELECT id FROM sources FOR UPDATE').fetchall()
        seed_observations(c)
        existing=set(c.execute(select(metadata.tables['sources'].c.id)).scalars())
        added=0
        for row in rows:
            if row['id'] in existing:continue
            body=json.dumps(row,ensure_ascii=False)
            c.execute(metadata.tables['sources'].insert().values(id=row['id'],version=1,body=body))
            c.execute(metadata.tables['revisions'].insert().values(id=row['id'],version=1,body=body,actor='bundled_seed_import',created=time.time()))
            added+=1
    return {'added':added,'skipped':len(rows)-added,'seed_total':len(rows)}
