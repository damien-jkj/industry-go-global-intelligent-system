"""Pinned procedural extracts for product screening only, never policy decisions."""
import hashlib
import json
from pathlib import Path

from sqlalchemy import select

from .database import candidates, engine, watches
from .policy_notes import reading_note

PINS = json.loads((Path(__file__).resolve().parents[1] / 'data/process_guides.json').read_text('utf8'))


def fingerprint(row, note):
    raw = json.dumps([row, note], ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(raw.encode()).hexdigest()


def pinned_page(row):
    pin = PINS.get(row['id'])
    if pin and (note := reading_note(row)) and fingerprint(row, note) == pin['record_sha256']:
        return pin['page_sha256']
    return None


def stale_guides(ids):
    """A failed latest check, changed source or unresolved divergence pauses use."""
    bad = set()
    with engine().connect() as db:
        for w in db.execute(select(watches).where(watches.c.source_id.in_(ids))):
            if (w.last_hash and w.last_hash != PINS[w.source_id]['page_sha256']) or (
                    w.last_checked and (not w.last_success or w.last_checked > w.last_success)):
                bad.add(w.source_id)
        pending = select(candidates.c.source_id, candidates.c.body_hash).where(
            candidates.c.source_id.in_(ids), candidates.c.status == 'pending')
        for sid, digest in db.execute(pending):
            if digest != PINS[sid]['page_sha256']:
                bad.add(sid)
    return bad


def process_guides(rows, request, rules):
    if request.business != '一般贸易出口':
        return []
    guides = []
    for row in rows:
        sid = row['id']
        pin = PINS.get(sid)
        rule = rules.get(sid)
        if not pin or not rule or rule != (request.country, None, request.business, pin['topic'], None, None):
            continue
        note = reading_note(row)
        if not note or fingerprint(row, note) != pin['record_sha256']:
            continue
        guides.append(dict(source_id=sid, version=row['version'], topic=pin['topic'],
                           publisher=row['publisher'], url=row['url'], note=note,
                           page_sha256=pin['page_sha256'], admission='process_reference',
                           reviewed=False, review_status=row['reviewStatus']))
    if not guides:
        return []
    blocked = stale_guides([g['source_id'] for g in guides])
    return [g for g in guides if g['source_id'] not in blocked]
