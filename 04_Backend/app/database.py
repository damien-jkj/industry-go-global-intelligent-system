"""SQLAlchemy storage: MySQL in application mode, explicit SQLite only in tests."""
import os
from functools import lru_cache
from sqlalchemy.engine import make_url
from sqlalchemy import create_engine,MetaData,Table,Column,String,Integer,Text,Float,text
metadata=MetaData()
users=Table('users',metadata,Column('account',String(80),primary_key=True),Column('salt',String(64),nullable=False),Column('hash',String(256),nullable=False),Column('role',String(40),nullable=False))
sessions=Table('sessions',metadata,Column('token_hash',String(64),primary_key=True),Column('account',String(80),nullable=False,index=True),Column('expires',Float,nullable=False))
sources=Table('sources',metadata,Column('id',String(100),primary_key=True),Column('version',Integer,nullable=False),Column('body',Text,nullable=False))
revisions=Table('revisions',metadata,Column('id',String(100),primary_key=True),Column('version',Integer,primary_key=True),Column('body',Text),Column('actor',String(80)),Column('created',Float))

@lru_cache(maxsize=8)
def engine_for(url):
    return create_engine(url,pool_pre_ping=True,**({'connect_args':{'timeout':10}} if make_url(url).get_backend_name() == 'sqlite' else {'connect_args':{'connect_timeout':5}}))

def engine():
    test_url=os.environ.get('APP_TEST_SQLITE_URL')
    if test_url:return engine_for(test_url)
    from sqlalchemy.engine import URL
    from fastapi import HTTPException
    password=os.environ.get('MYSQL_PASSWORD')
    if password is None:raise HTTPException(503,detail={'code':'DATABASE_NOT_CONFIGURED'})
    return engine_for(URL.create('mysql+pymysql',username=os.environ.get('MYSQL_USER','go_global'),password=password,host=os.environ.get('MYSQL_HOST','127.0.0.1'),port=int(os.environ.get('MYSQL_PORT','3306')),database=os.environ.get('MYSQL_DATABASE','go_global'),query={'charset':'utf8mb4'}))

class Connection:
    def __init__(self):
        self.engine=engine();metadata.create_all(self.engine);self.connection=self.engine.connect()
    def execute(self,query,args=()):
        parts=query.split('?')
        if len(parts)-1!=len(args):raise ValueError('parameter mismatch')
        sql=parts[0]
        for i,p in enumerate(parts[1:]):sql+=f':p{i}'+p
        result=self.connection.execute(text(sql),{f'p{i}':v for i,v in enumerate(args)})
        return result.mappings() if result.returns_rows else result
    def commit(self):self.connection.commit()
    def close(self):self.connection.close()
    def source_for_update(self,source_id):
        suffix=' FOR UPDATE' if self.engine.dialect.name=='mysql' else ''
        return self.execute('SELECT * FROM sources WHERE id=?'+suffix,(source_id,)).fetchone()
# Refresh jobs and review candidates are separate from published evidence.
watches=Table('source_watches',metadata,Column('source_id',String(100),primary_key=True),Column('enabled',Integer,nullable=False),Column('interval_hours',Integer,nullable=False),Column('next_due',Float,nullable=False),Column('last_checked',Float),Column('last_success',Float),Column('last_hash',String(64)),Column('lease_until',Float,nullable=False))
refresh_jobs=Table('refresh_jobs',metadata,Column('id',String(64),primary_key=True),Column('source_id',String(100),nullable=False),Column('actor',String(80)),Column('started',Float,nullable=False),Column('finished',Float),Column('status',String(40),nullable=False),Column('message',String(300)),Column('candidate_id',String(64)))
candidates=Table('update_candidates',metadata,Column('id',String(64),primary_key=True),Column('source_id',String(100),nullable=False),Column('base_version',Integer,nullable=False),Column('body_hash',String(64),nullable=False),Column('body_text',Text,nullable=False),Column('summary',Text,nullable=False),Column('url',Text,nullable=False),Column('created',Float,nullable=False),Column('model_used',Integer,nullable=False),Column('status',String(30),nullable=False),Column('reviewer',String(80)),Column('reviewed',Float))

# Newly discovered official documents stay outside published evidence until reviewed.
discoveries=Table('discovered_documents',metadata,Column('url_key',String(64),primary_key=True),Column('feed_id',String(100),nullable=False),Column('url',Text,nullable=False),Column('body_hash',String(64),nullable=False,unique=True),Column('body_text',Text,nullable=False),Column('record',Text,nullable=False),Column('summary',Text,nullable=False),Column('model_used',Integer,nullable=False),Column('status',String(30),nullable=False),Column('created',Float,nullable=False),Column('reviewer',String(80)),Column('reviewed',Float),Column('published_id',String(100)))

# Academic API search configuration and asynchronous task progress.
academic_configs=Table('academic_configs',metadata,Column('provider',String(40),primary_key=True),Column('body',Text,nullable=False),Column('paging',Text,nullable=False))
academic_jobs=Table('academic_jobs',metadata,Column('id',String(64),primary_key=True),Column('provider',String(40),nullable=False),Column('status',String(30),nullable=False),Column('body',Text,nullable=False),Column('created',Float,nullable=False),Column('finished',Float))

# Immutable AI admission assessment history, including failed and repeated reviews.
academic_review_events=Table('academic_review_events',metadata,Column('id',String(64),primary_key=True),Column('candidate_key',String(64),nullable=False,index=True),Column('body',Text,nullable=False),Column('actor',String(80),nullable=False),Column('created',Float,nullable=False))


# Separate heartbeat/ownership record; DOUBLE avoids old MySQL FLOAT epoch rounding.
academic_runtime=Table('academic_job_runtime',metadata,
 Column('job_id',String(64),primary_key=True),Column('owner',String(80),nullable=False),
 Column('host',String(200),nullable=False),Column('process_id',Integer,nullable=False),
 Column('heartbeat',Float(53),nullable=False),Column('stop_requested',Float(53)))
