import hashlib,json,os,secrets,time
from pathlib import Path
from threading import Lock
from .database import Connection
from .scope import in_scope
from fastapi import HTTPException,Header,Depends

# Serialize lazy table/seed initialization for simultaneous first requests.
# The caller's transaction starts after the lock has been released.
_bootstrap_lock = Lock()


def db():
    with _bootstrap_lock:
        c = Connection()
        try:
            _initialize(c)
            c.commit()
            return c
        except Exception:
            c.close()
            raise


def _initialize(c):
    if not c.execute('SELECT 1 FROM sources LIMIT 1').fetchone():
        rows=json.loads((Path(__file__).resolve().parents[1]/'data'/'sources.json').read_text(encoding='utf-8-sig'))
        for r in rows:
            if not in_scope(r):continue
            body=json.dumps(r,ensure_ascii=False);c.execute('INSERT INTO sources VALUES(?,1,?)',(r['id'],body));c.execute('INSERT INTO revisions VALUES(?,1,?,?,?)',(r['id'],body,'initial_import',time.time()))
    if os.environ.get('APP_DEMO_ACCOUNTS')=='1':
        for name,role in [('enterprise','企业用户'),('analyst','研究分析员'),('admin','管理员')]:
            if not c.execute('SELECT 1 FROM users WHERE account=?',(name,)).fetchone():
                salt = secrets.token_hex(16)
                digest = hashlib.scrypt(b'Demo123!', salt=salt.encode(), n=16384, r=8, p=1).hex()
                # A parallel worker may have inserted the account. Preserve its password and role.
                suffix = (' ON DUPLICATE KEY UPDATE account=account' if c.engine.dialect.name == 'mysql'
                          else ' ON CONFLICT(account) DO NOTHING')
                c.execute('INSERT INTO users VALUES(?,?,?,?)' + suffix, (name,salt,digest,role))

def read_sources():
    c=db()
    try:return [dict(json.loads(r['body']),version=r['version']) for r in c.execute('SELECT * FROM sources ORDER BY id') if in_scope(json.loads(r['body']))]
    finally:c.close()

def current_user(authorization: str=Header(default='')):
    if not authorization.startswith('Bearer '):raise HTTPException(401,detail={'code':'LOGIN_REQUIRED'})
    digest=hashlib.sha256(authorization[7:].encode()).hexdigest();c=db()
    try:row=c.execute('SELECT u.account,u.role FROM sessions s JOIN users u ON u.account=s.account WHERE s.token_hash=? AND s.expires>?',(digest,time.time())).fetchone()
    finally:c.close()
    if not row:raise HTTPException(401,detail={'code':'SESSION_EXPIRED'})
    return dict(row)

def reviewer(user=Depends(current_user)):
    if user['role'] not in ['研究分析员','管理员']:raise HTTPException(403,detail={'code':'FORBIDDEN'})
    return user
