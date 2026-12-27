"""Observation ledger. Collectors have no write path to published policies or reports."""
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx
from sqlalchemy import Table, Column, String, Text, Float, Integer, select
from sqlalchemy.exc import IntegrityError

from .database import metadata, engine, sources
from .tariff_collect import FEEDS, HS, collect, parse
from .tariff_history import TABLES

runs = Table('tariff_checks',metadata,
             Column('id',Integer,primary_key=True,autoincrement=True),
             Column('feed',String(32),nullable=False,index=True),
             Column('started',Float,nullable=False),
             Column('status',String(20),nullable=False),
             Column('body',Text,nullable=False))
reviews = Table('tariff_receipts',metadata,
                Column('feed',String(32),primary_key=True),
                Column('digest',String(64),primary_key=True),
                Column('actor',String(80),nullable=False),
                Column('seen',Float,nullable=False))
leases = Table('tariff_leases',metadata,
               Column('feed',String(32),primary_key=True),
               Column('started',Float,nullable=False))
DAY = 86400
SNAPSHOTS = json.loads((Path(__file__).resolve().parents[1]/'data/tariff_observations.json').read_text('utf8'))


def seed_observations(connection):
    existing=set(connection.scalars(select(runs.c.feed).where(runs.c.status=='ok').distinct()))
    for key,doc in SNAPSHOTS.items():
        if key not in existing:
            connection.execute(runs.insert().values(feed=key,status='ok',
                started=datetime.fromisoformat(doc['fetched_at']).timestamp(),
                body=json.dumps(doc,ensure_ascii=False)))


def iso(stamp):
    return datetime.fromtimestamp(stamp,timezone.utc).isoformat()


def db_engine():
    db=engine()
    metadata.create_all(db)
    return db


def record(key, result, started):
    with db_engine().begin() as c:
        c.execute(runs.insert().values(feed=key,started=started,status=result['status'],
                  body=json.dumps(result,ensure_ascii=False,allow_nan=False)))


def import_document(key, path):
    if path.stat().st_size > 64*1024*1024:
        raise ValueError('size')
    doc = parse(key,path.read_bytes())
    record(key,dict(doc,status='ok',url=None,attempts=[],local=True),time.time())
    return doc['digest']


def claim(key, minimum=60, *, automatic=False):
    db=db_engine()
    now=time.time()
    with db.begin() as c:
        last=latest(c,key)
        if automatic:
            minimum = 7*DAY if last and last['status']=='ok' else DAY
        if last and last['started'] > now-minimum:
            return None
        c.execute(leases.delete().where(leases.c.feed==key,leases.c.started<now-7200))
        try:
            c.execute(leases.insert().values(feed=key,started=now))
        except IntegrityError:
            return None
    return now


def sync(key, started):
    try:
        with httpx.Client(timeout=httpx.Timeout(30,connect=10),follow_redirects=False,
                          trust_env=False) as client:
            result = collect(key,client)
        record(key,result,started)
        return result['status']
    finally:
        with engine().begin() as c:
            c.execute(leases.delete().where(leases.c.feed==key))


def scheduled():
    if os.getenv('TARIFF_SYNC') != '1':
        return
    for key in FEEDS:
        if key=='wto-idb' and not os.getenv('WTO_TTD_KEY','').strip():
            continue
        if started:=claim(key,automatic=True):
            sync(key,started)
            break  # one remote feed per poll


def latest(c,key,success=False):
    q=select(runs).where(runs.c.feed==key)
    if success:
        q=q.where(runs.c.status=='ok')
    return c.execute(q.order_by(runs.c.started.desc(),runs.c.id.desc()).limit(1)).mappings().first()


def acknowledge(key,digest,actor):
    current=next((item for item in status()['items'] if item['key']==key),None)
    if not current or current['priority'] in ('conflict','refresh'):
        return False
    with db_engine().begin() as c:
        last=latest(c,key,True)
        if not last or json.loads(last['body'])['digest']!=digest:
            return False
        try:
            c.execute(reviews.insert().values(feed=key,digest=digest,actor=actor,seen=time.time()))
        except IntegrityError:
            pass
    return True


def notification_window(country, month=None):
    """Only project national metadata. A notification never determines a duty."""
    with engine().connect() as c:
        row = latest(c, 'wto-idb', True)
        if not row:
            return None
        recent = latest(c, 'wto-idb')
    years = json.loads(row['body']).get('years', {}).get(country, {})
    if not years:
        return None
    notified = [year for year, flag in years.items() if flag == 'Yes']
    return dict(latest_year=max(notified, default=None), checked=iso(row['started'])[:10],
                target_year=month[:4] if month else None,
                target_flag=years.get(month[:4]) if month else None,
                stale=recent['status']!='ok' or time.time()-row['started']>30*DAY)


def status():
    items=[]
    with db_engine().connect() as c:
        busy=set(c.scalars(select(leases.c.feed).where(leases.c.started>time.time()-7200)))
        for key,config in FEEDS.items():
            last,good=latest(c,key),latest(c,key,True)
            body=json.loads(last['body']) if last else {}
            sample=json.loads(good['body']) if good else {}
            item=dict(config,key=key,busy=key in busy,status=last['status'] if last else 'never',
                      checked=iso(last['started']) if last else None,
                      success=iso(good['started']) if good else None,
                      stale=not good or time.time()-good['started']>30*DAY,
                      attempts=body.get('attempts',[]),sample=sample,issues=[],seen=False)
            if good:
                item['seen']=bool(c.scalar(select(reviews.c.seen).where(
                    reviews.c.feed==key,reviews.c.digest==sample['digest'])))
                if 'rates' in sample:
                    baseline=TABLES[config['country']][config['scheme']]['percent']
                    item['baseline']=baseline
                    item['issues']=[hs for hs in HS if sample['rates'][hs]!=baseline]
            items.append(item)
    # The ministry and investment board are independent publications, not two mirrors.
    base,other=(next(x for x in items if x['key']==k) for k in ('id-base','id-bkpm'))
    if base['sample'] and other['sample']:
        for hs in HS:
            if base['sample']['rates'][hs]!=other['sample']['rates'][hs]:
                for item in (base,other):
                    item.setdefault('disagreements',[]).append(hs)
    for item in items:
        item['priority']='conflict' if item['issues'] or item.get('disagreements') else (
            'refresh' if item['stale'] or item['status']!='ok' else
            'unread' if not item['seen'] else 'seen')
    order={'conflict':0,'refresh':1,'unread':2,'seen':3}
    items.sort(key=lambda x:order[x['priority']])
    return dict(items=items,wto_configured=bool(os.getenv('WTO_TTD_KEY','').strip()),
                schedule_requested=os.getenv('TARIFF_SYNC')=='1')


def impact(report):
    screen=report['screening']
    refs={x['id']:x['version'] for x in screen.get('evidence',[])}
    refs.update({x['source_id']:x['version'] for x in screen.get('process_guides',[])})
    refs.update({x['source_id']:x['version'] for x in screen.get('excluded',[])})
    with db_engine().connect() as c:
        versions=dict(c.execute(select(sources.c.id,sources.c.version).where(
            sources.c.id.in_(refs))).all())
    changes=[dict(source_id=k,before=v,after=versions.get(k)) for k,v in refs.items() if versions.get(k)!=v]
    alerts=[]
    table=screen.get('tariff_history')
    if table:
        codes={row['code'].replace('.','') for row in table['codes']}
        for item in status()['items']:
            if item['country']!=table['country'] or not item['sample']:
                continue
            for code in sorted(codes.intersection(HS)):
                if item['sample']['rates'][code]!=table[item['scheme']]['percent']:
                    alerts.append(dict(title=item['title'],code=code))
    return dict(changes=changes,alerts=alerts)
