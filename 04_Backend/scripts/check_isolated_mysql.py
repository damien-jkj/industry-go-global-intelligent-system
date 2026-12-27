"""Exercise the data pipeline in a disposable, socket-only MySQL instance.

Run from 04_Backend with .venv/bin/python scripts/check_isolated_mysql.py.
Set MYSQL_TEST_BASE to the MySQL installation directory if necessary.
"""
import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from unittest.mock import patch

import pymysql
from sqlalchemy.engine import URL

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@contextmanager
def temporary_mysql():
    base = Path(os.getenv("MYSQL_TEST_BASE", "/opt/homebrew/opt/mysql@8.0")).resolve()
    with tempfile.TemporaryDirectory(prefix="yh-", dir="/tmp") as tmp:
        socket = tmp + "/mysql.sock"
        log = Path(tmp) / "mysql.log"
        cmd = [str(base / "bin/mysqld"), "--no-defaults", f"--basedir={base}",
               f"--datadir={tmp}/data", f"--log-error={log}", "--skip-networking",
               "--mysqlx=OFF", "--secure-file-priv=NULL", f"--socket={socket}",
               f"--pid-file={tmp}/mysql.pid"]
        try:
            subprocess.run(cmd + ["--initialize-insecure"], check=True, timeout=90)
            server = subprocess.Popen(cmd)
            try:
                for _ in range(200):
                    if server.poll() is not None:
                        raise RuntimeError("MySQL stopped during startup")
                    try:
                        db = pymysql.connect(unix_socket=socket, user="root", connect_timeout=2)
                        break
                    except pymysql.OperationalError:
                        time.sleep(.1)
                else:
                    raise TimeoutError("MySQL socket did not become ready")
                with db, db.cursor() as cursor:
                    cursor.execute("CREATE DATABASE yh_test CHARACTER SET utf8mb4 COLLATE utf8mb4_bin")
                    cursor.execute("SELECT VERSION(), @@skip_networking")
                    version, isolated = cursor.fetchone()
                    assert isolated == 1
                    print("MySQL", version, "TCP disabled")
                url = URL.create("mysql+pymysql", username="root", database="yh_test",
                                 query={"unix_socket": socket, "charset": "utf8mb4"})
                yield url.render_as_string(hide_password=False)
            finally:
                if server.poll() is None:
                    server.terminate()
                    server.wait(timeout=30)
        except Exception:
            if log.exists():
                print(log.read_text()[-1500:], file=sys.stderr)
            raise


def verify_schedules(client):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from sqlalchemy import update
    from app.database import engine, watches
    from app.refresh_service import check_source, due_sources
    from app.discovery_service import scan

    feed = "discovery:iea-reports"
    config = dict(enabled=True, interval_hours=24, use_ai=False)
    filters = dict(countries=["泰国"], require_quantitative=True, min_score=40)
    path = f"/api/discovery/feeds/{feed}/schedule"
    client.put(path, json={**config, "filters": filters}).raise_for_status()
    engine().dispose()  # Reload persisted settings on fresh connections.
    assert feed in due_sources()
    with patch("app.discovery_service.robots_for", side_effect=TimeoutError):
        failed = scan(feed, "scheduler", scheduled=True)
    assert failed["status"] == "failed"
    assert all(failed["filter_policy"][key] == val for key, val in filters.items())
    assert feed not in due_sources()
    client.put(path, json={**config, "enabled": False}).raise_for_status()
    assert scan(feed, "scheduler", scheduled=True)["status"] == "busy"

    sid = "IEA-2026-TH"
    path = f"/api/updates/sources/{sid}/schedule"
    client.put(path, json=config).raise_for_status()
    gate = Barrier(2, timeout=10)

    def attempt(_):
        gate.wait()
        return check_source(sid, "scheduler", scheduled=True)["status"]

    with patch("app.refresh_service.fetch_text", return_value=("concurrent" * 60, "test")) as fetch, \
            patch("app.refresh_service.make_summary") as summarize, \
            ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(attempt, range(2))) == ["busy", "candidate"]
        fetch.assert_called_once()
        summarize.assert_not_called()
    assert sid not in due_sources()
    with engine().begin() as conn:
        conn.execute(update(watches).where(watches.c.source_id == sid)
                     .values(lease_until=time.time()+3600, next_due=0))
    assert sid not in due_sources()
    with engine().begin() as conn:
        conn.execute(update(watches).where(watches.c.source_id == sid)
                     .values(lease_until=time.time()-3600))
    assert sid in due_sources()
    client.put(path, json={**config, "enabled": False}).raise_for_status()
    assert sid not in due_sources()
    print("schedule: filters restored, failure deferred, two claims / one fetch, AI off, lease expiry, disabled")


def verify():
    from fastapi.testclient import TestClient
    from app.main import app
    from app.database import engine
    from app.import_seed import import_seed
    from app.refresh_service import check_source
    assert engine().url.database == "yh_test"
    first, repeat = import_seed(), import_seed()
    assert first["added"] == first["seed_total"] > 0 and repeat["added"] == 0
    print("seed", first, repeat)
    with TestClient(app) as client:
        auth = client.post("/api/auth/login", json={"account":"admin", "password":"Demo123!"})
        client.headers["Authorization"] = "Bearer " + auth.raise_for_status().json()["token"]
        scope = {"countries":["泰国", "印度尼西亚"], "industry":"新能源汽车"}
        for field in (2, 6):
            endpoint = f"/api/decision/statistics/{field}"
            result = client.post(endpoint, json=scope).raise_for_status().json()
            again = client.post(endpoint, json=scope).raise_for_status().json()
            assert result["added"] + result["skipped"] > 0
            assert again["added"] == 0 and again["skipped"] >= result["added"]
            print("snapshot", field, "added", result["added"], "repeat skipped", again["skipped"])
        sid = "IEA-2026-TH"
        path = "/api/sources/" + sid
        before = client.get(path).raise_for_status().json()
        with patch("app.refresh_service.fetch_text", side_effect=[
                ("baseline " * 60, before["url"]), ("change " * 60, before["url"]),
                ("change " * 60, before["url"])]):
            statuses = [check_source(sid, "admin", False) for _ in range(3)]
        assert [s["status"] for s in statuses] == ["baseline", "candidate", "unchanged"]
        assert client.get(path).json()["version"] == before["version"]
        decision = "/api/updates/candidates/" + statuses[1]["candidate_id"] + "/decision"
        payload = dict(action="publish", summary="隔离测试", period="2025", scope="测试样本")
        client.post(decision, json=payload).raise_for_status()
        assert client.post(decision, json=payload).status_code == 409
        assert client.get(path).json()["version"] == before["version"] + 1
        assert len(client.get(path+"/versions").json()["items"]) == 2
        assert client.put(path, json=dict(expected_version=before["version"], summary="old",
                                         reviewStatus="待人工复核")).status_code == 409
        markets = client.post("/api/decision/scan", json={**scope, "include_pending":False}).raise_for_status().json()["markets"]
        assert [m["source_count"] for m in markets] == [1, 0]
        print("synthetic update: baseline, candidate, unchanged, publish v2, stale writes 409, reviewed scan [1, 0]")
        verify_schedules(client)
    engine().dispose()


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O to enable verification")
    with temporary_mysql() as url, patch.dict(os.environ, APP_TEST_SQLITE_URL=url,
            APP_DEMO_ACCOUNTS="1", LLM_ENABLED="0", QA_DEEPSEEK_API_KEY="", TRUST_V5="0"):
        verify()
