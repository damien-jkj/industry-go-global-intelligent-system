"""Preview the built UI and real API on loopback with disposable MySQL."""
import argparse
import os
from pathlib import Path
from unittest.mock import patch

from check_isolated_mysql import temporary_mysql


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8173)
    parser.add_argument('--report-snapshots', action='store_true',
                        help='Seed the two verified annual feeds for report previews')
    args = parser.parse_args()
    dist = Path(__file__).resolve().parents[2] / '05_Frontend' / 'dist'
    if not (dist / 'index.html').is_file():
        parser.error('Build 05_Frontend with VITE_USE_BACKEND=true VITE_API_BASE_URL=/api first')
    if not 1024 <= args.port <= 65535:
        parser.error('Use an unprivileged port between 1024 and 65535')

    # Set scope before importing services that read flags at module import time.
    with temporary_mysql() as url, patch.dict(os.environ, APP_TEST_SQLITE_URL=url,
            APP_DEMO_ACCOUNTS='1', LLM_ENABLED='0', QA_DEEPSEEK_API_KEY='', TRUST_V5='0', TRUST_PAGES='0'):
        import uvicorn
        from fastapi.staticfiles import StaticFiles
        from app.database import engine
        from app.import_seed import import_seed
        from app.main import app

        if engine().url.database != 'yh_test' or not engine().url.query.get('unix_socket'):
            raise RuntimeError('Expected disposable MySQL over a local socket')
        try:
            print('Temporary preview, all database changes expire on exit.', import_seed(), flush=True)
            if args.report_snapshots:
                from sync_report_snapshots import sync
                print('Report snapshots', sync(True), flush=True)
            # Only disposable previews advertise this marker to browser acceptance tests.
            @app.get('/api/preview/enterprise-test')
            def acceptance_preview():
                return {'isolated': True, 'snapshots': args.report_snapshots, 'model': False}

            app.mount('/', StaticFiles(directory=dist, html=True))
            uvicorn.run(app, host='127.0.0.1', port=args.port)
        finally:
            engine().dispose()


if __name__ == '__main__':
    main()
