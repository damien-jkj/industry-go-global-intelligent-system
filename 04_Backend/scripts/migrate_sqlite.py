"""Copy an explicitly selected SQLite database into EMPTY MySQL tables."""
import argparse,sqlite3,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from app.database import engine,metadata
from sqlalchemy import select,func

def migrate(source):
    source=Path(source).resolve()
    if not source.is_file():raise ValueError('SQLite input does not exist')
    target=engine()
    if target.dialect.name!='mysql':raise ValueError('Target must be MySQL')
    old=sqlite3.connect(source.as_uri()+'?mode=ro',uri=True);old.row_factory=sqlite3.Row
    try:
        data={name:[dict(r) for r in old.execute('SELECT * FROM '+name)] for name in ['users','sources','revisions']}
        metadata.create_all(target)
        with target.begin() as connection:
            for table in metadata.sorted_tables:
                if connection.scalar(select(func.count()).select_from(table)):raise ValueError('Target must be empty; refusing overwrite')
            for name,rows in data.items():
                if rows:connection.execute(metadata.tables[name].insert(),rows)
            for name,rows in data.items():
                if connection.scalar(select(func.count()).select_from(metadata.tables[name]))!=len(rows):raise ValueError('Row count mismatch')
        print('Migrated users, source records and revisions; source unchanged. Sessions intentionally not copied.')
    finally:old.close()
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--sqlite',required=True);args=parser.parse_args()
    try:migrate(args.sqlite)
    except Exception as exc:print('Migration failed; no rows committed. Check configuration and empty target. Error type:',type(exc).__name__);sys.exit(1)
