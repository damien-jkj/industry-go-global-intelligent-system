"""Persist scheduler options separately so existing source_watches need no ALTER."""
import json

from sqlalchemy import func, Column, String, Table, Text, delete, insert, select, update

from .database import engine, metadata, watches, refresh_jobs

settings = Table("source_watch_settings", metadata,
                 Column("source_id", String(100), primary_key=True),
                 Column("options", Text, nullable=False))


def configure(key, body):
    # The caller has already initialized the watch. Lock it before replacing options.
    options = body.model_dump(exclude={"enabled", "interval_hours"}, exclude_none=True)
    with engine().begin() as conn:
        conn.execute(update(watches).where(watches.c.source_id == key).values(
            enabled=int(body.enabled), interval_hours=body.interval_hours, next_due=0))
        if options:
            previous = get_options(conn, key)
            conn.execute(delete(settings).where(settings.c.source_id == key))
            conn.execute(insert(settings).values(
                source_id=key, options=json.dumps({**previous, **options}, ensure_ascii=False)))


def get_options(conn, key):
    raw = conn.scalar(select(settings.c.options).where(settings.c.source_id == key))
    return json.loads(raw) if raw else {}


def states(conn):
    options = {k: json.loads(v) for k, v in conn.execute(select(settings))}
    result = {r['source_id']: {**r, 'use_ai': False, **options.get(r['source_id'], {})}
            for r in conn.execute(select(watches)).mappings()}

    # The general history endpoint only returns the most recent 100 jobs globally.
    j = refresh_jobs.c
    latest = select(j.source_id, j.started, j.status, j.message, func.row_number().over(
        partition_by=j.source_id, order_by=(j.started.desc(), j.id.desc())
    ).label('position')).subquery()
    for row in conn.execute(select(latest).where(latest.c.position == 1)).mappings():
        if row['source_id'] in result:
            result[row['source_id']]['latest'] = {k: row[k] for k in ('started','status','message')}
    return result
