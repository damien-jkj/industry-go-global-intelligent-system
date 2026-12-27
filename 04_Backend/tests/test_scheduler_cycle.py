import sys

import httpx
import pytest
from sqlalchemy.exc import OperationalError

from app import academic_service
from scripts import run_updates as scheduler


def test_database_interruption_waits_before_polling_again(monkeypatch, capsys):
    calls = []
    def poll():
        calls.append('poll')
        if len(calls) == 1:
            raise OperationalError('private connection', None, RuntimeError('offline'))
        return ['source']
    def sleep(seconds):
        calls.append(seconds)
        if seconds == 2:
            raise KeyboardInterrupt
    monkeypatch.setattr(scheduler, 'due_sources', poll)
    monkeypatch.setattr(scheduler.time, 'sleep', sleep)
    monkeypatch.setattr(scheduler, 'check_source', lambda *args, **kwargs: {'status':'unchanged'})
    monkeypatch.setattr(sys, 'argv', ['run_updates.py', '--poll-seconds','45'])
    assert scheduler.main() == 0
    assert calls == ['poll',45,'poll',2]
    assert 'private connection' not in capsys.readouterr().out


def test_failure_isolated_and_once_reports_failure(monkeypatch):
    monkeypatch.setattr(scheduler, 'due_sources', lambda:['discovery:one','academic:two'])
    monkeypatch.setattr(scheduler.time, 'sleep', lambda _:None)
    def broken(*args, **kwargs):
        raise ValueError('temporary error')
    seen = []
    monkeypatch.setattr(scheduler, 'scan', broken)
    monkeypatch.setattr(scheduler, 'create_job', lambda provider,actor,scheduled:seen.append(provider))
    monkeypatch.setattr(sys, 'argv', ['run_updates.py','--once'])
    assert scheduler.main() == 1
    assert seen == ['two']


@pytest.mark.parametrize('provider', ['crossref','europepmc'])
def test_anonymous_provider_reports_http_status_without_url(provider, monkeypatch):
    client = httpx.Client
    def failed(request):
        return httpx.Response(503)
    monkeypatch.setattr(httpx, 'Client', lambda **kw: client(transport=httpx.MockTransport(failed), **kw))
    with pytest.raises(academic_service.AcademicError) as err:
        academic_service.request_page(provider,'thailand electric vehicle demand',academic_service.DEFAULT,0)
    assert str(err.value)==provider.upper()+'_HTTP_503'
