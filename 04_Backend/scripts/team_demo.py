"""Cross-platform single-user preview. Never set keys in the frontend."""
import argparse
import getpass
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import warnings
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT.parent / '05_Frontend'
sys.path.insert(0, str(ROOT))


def build():
    npm = shutil.which('npm')
    if not npm:
        raise SystemExit('Install Node.js and npm first.')
    env = {k:v for k,v in os.environ.items() if not k.upper().endswith(('API_KEY','PASSWORD','TOKEN'))}
    env.update(VITE_USE_BACKEND='true', VITE_API_BASE_URL='/api')
    for command in (['ci','--no-audit','--no-fund'], ['run','build']):
        subprocess.run([npm,*command],cwd=WEB,env=env,check=True)


def settings(live):
    config = dict(APP_DEMO_ACCOUNTS='1', LLM_ENABLED='0', QA_DEEPSEEK_API_KEY='', TRUST_V5='0', TRUST_PAGES='0',
                  LLM_BASE_URL='https://api.deepseek.com', LLM_MODEL='deepseek-flash',
                  DEEPSEEK_API_KEY='', DASHSCOPE_API_KEY='', QWEN_API_KEY='')
    if live:
        key = os.getenv('DEEPSEEK_API_KEY','').strip()
        if not key:
            if not sys.stdin.isatty():
                raise SystemExit('Run in an interactive terminal or set DEEPSEEK_API_KEY.')
            with warnings.catch_warnings():
                warnings.simplefilter('error',getpass.GetPassWarning)
                key = getpass.getpass('Personal DeepSeek key (hidden): ').strip()
        if not key.startswith('sk-') or not key.isascii() or any(ch.isspace() for ch in key):
            raise SystemExit('Invalid DeepSeek key format.')
        config.update(LLM_ENABLED='1',DEEPSEEK_API_KEY=key)
    return config


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build',action='store_true',help='Install locked frontend dependencies and build')
    parser.add_argument('--ai',action='store_true',help='Enable paid DeepSeek calls with your own key')
    parser.add_argument('--port',type=int,default=8174)
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error('Use a port from 1024 to 65535')
    if args.build:
        build()
    if not (WEB/'dist/index.html').is_file():
        parser.error('Add --build on first launch')
    config = settings(args.ai)
    with tempfile.TemporaryDirectory() as tmp:
        database = Path(tmp)/'demo.db'
        config['APP_TEST_SQLITE_URL'] = 'sqlite:///'+database.as_posix()
        with patch.dict(os.environ,config):
            import uvicorn
            from fastapi.staticfiles import StaticFiles
            from app.main import app
            from app.database import engine
            from app.import_seed import import_seed
            from sync_report_snapshots import sync
            if Path(engine().url.database) != database:
                raise RuntimeError('Expected isolated database')
            try:
                import_seed()
                sync(True)
                app.mount('/',StaticFiles(directory=WEB/'dist', html=True))
                print('Paid DeepSeek calls enabled.' if args.ai else 'Model disabled.',flush=True)
                print('Temporary demo. Export before stopping. http://127.0.0.1:'+str(args.port),flush=True)
                uvicorn.run(app,host='127.0.0.1',port=args.port)
            finally:
                engine().dispose()


if __name__=='__main__':
    main()
