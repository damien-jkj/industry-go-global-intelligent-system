from fastapi.testclient import TestClient

from app.main import app


def test_return_to_historical_official_text_can_be_reviewed_again(monkeypatch):
    client = TestClient(app)
    login = client.post('/api/auth/login', json={'account': 'admin', 'password': 'Demo123!'})
    client.headers['Authorization'] = 'Bearer ' + login.json()['token']
    sources = client.get('/api/updates/sources').json()['items']
    source = next(row for row in sources if row['id'] == 'IEA-2026-TH')
    source_url = '/api/sources/' + source['id']
    current_text = 'Original official text. ' * 12
    monkeypatch.setattr('app.refresh_service.fetch_text', lambda url: (current_text, url))

    def check():
        response = client.post('/api/updates/check', json={'source_id': source['id'], 'use_ai': False})
        assert response.status_code == 200
        return response.json()

    def publish(candidate, summary):
        response = client.post(
            '/api/updates/candidates/' + candidate['candidate_id'] + '/decision',
            json={'action': 'publish', 'summary': summary, 'period': '2025', 'scope': 'Thailand'},
        )
        assert response.status_code == 200

    assert check()['status'] == 'baseline'
    assert check()['status'] == 'unchanged'

    text_a = 'Official text A. ' * 12
    current_text = text_a
    first_a = check()
    assert first_a['status'] == 'candidate'
    assert check()['status'] == 'unchanged'
    assert client.get(source_url).json()['version'] == 1
    publish(first_a, 'Reviewed A')

    current_text = 'Official text B. ' * 12
    change_b = check()
    assert change_b['status'] == 'candidate'
    publish(change_b, 'Reviewed B')

    current_text = text_a
    restored_a = check()
    assert restored_a['status'] == 'candidate'
    assert restored_a['candidate_id'] != first_a['candidate_id']
    assert check()['status'] == 'unchanged'
    assert client.get(source_url).json()['summary'] == 'Reviewed B'
    pending = client.get('/api/updates/candidates').json()['items']
    assert [(row['id'], row['base_version'], row['url']) for row in pending] == [
        (restored_a['candidate_id'], 3, source['url']),
    ]
    publish(restored_a, 'Reviewed restored A')
    assert client.get(source_url).json()['version'] == 4
    history = client.get(source_url + '/versions').json()['items']
    assert [row['version'] for row in history] == [4, 3, 2, 1]

    current_text = 'Official text C. ' * 12
    change_c = check()
    assert change_c['status'] == 'candidate'
    current_text = text_a
    assert check()['status'] == 'unchanged'
    current_text = 'Official text C. ' * 12
    assert check()['status'] == 'unchanged'
    pending = client.get('/api/updates/candidates').json()['items']
    assert [row['id'] for row in pending] == [change_c['candidate_id']]


def test_damaged_pdf_text_is_not_evidence():
    import pytest
    from app.refresh_service import check_extracted_text
    for character in ('\x0f', '\ufffd'):
        with pytest.raises(ValueError, match='UNREADABLE_TEXT'):
            check_extracted_text(('พ1012' + character + '21') * 40)
    check_extracted_text('充电站 สถานีชาร์จ\n' * 30 + '\ufffd')
