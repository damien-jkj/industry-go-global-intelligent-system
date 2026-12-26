import pytest
from scripts.team_demo import settings


def test_no_implicit_model_or_custom_endpoint(monkeypatch):
    monkeypatch.setenv('DEEPSEEK_API_KEY','sk-test-only')
    monkeypatch.setenv('LLM_BASE_URL','https://example.invalid')
    assert settings(False)['DEEPSEEK_API_KEY']==''
    assert settings(False)['LLM_ENABLED']=='0'
    assert settings(True)['LLM_BASE_URL']=='https://api.deepseek.com'
    assert settings(True)['LLM_ENABLED']=='1'


def test_personal_key_is_hidden_and_not_printed(monkeypatch,capsys):
    monkeypatch.delenv('DEEPSEEK_API_KEY',raising=False)
    monkeypatch.setattr('sys.stdin.isatty',lambda:True)
    monkeypatch.setattr('getpass.getpass',lambda _: 'sk-personal-demo')
    assert settings(True)['DEEPSEEK_API_KEY']=='sk-personal-demo'
    assert 'sk-personal-demo' not in str(capsys.readouterr())
    monkeypatch.setattr('getpass.getpass',lambda _: 'invalid')
    with pytest.raises(SystemExit):
        settings(True)
