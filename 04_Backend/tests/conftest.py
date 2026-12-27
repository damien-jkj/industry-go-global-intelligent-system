import os
import pytest
@pytest.fixture(autouse=True)
def isolated_db(tmp_path,monkeypatch):
    monkeypatch.setenv('APP_TEST_SQLITE_URL','sqlite:///'+str(tmp_path/'test.sqlite3'))
    monkeypatch.setenv('APP_DEMO_ACCOUNTS','1')
    monkeypatch.delenv('LLM_ENABLED',raising=False)
    monkeypatch.delenv('QA_DEEPSEEK_API_KEY',raising=False)
