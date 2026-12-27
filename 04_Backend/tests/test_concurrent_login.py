from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from app.routes import Login, login
from app.store import db


def test_parallel_first_login_preserves_existing_accounts():
    start = Barrier(3)

    def sign_in(_):
        start.wait(timeout=10)
        return login(Login(account='enterprise', password='Demo123!'))

    with ThreadPoolExecutor(max_workers=3) as pool:
        results = list(pool.map(sign_in, range(3)))
    assert len({r['token'] for r in results}) == 3
    c = db()
    try:
        assert len(c.execute('SELECT account FROM users').fetchall()) == 3
        assert len(c.execute('SELECT id FROM sources').fetchall()) > 0
        c.execute("UPDATE users SET role=? WHERE account=?", ('研究分析员', 'enterprise'))
        c.commit()
    finally:
        c.close()
    user = login(Login(account='enterprise', password='Demo123!'))['user']
    assert user['role'] == '研究分析员'
