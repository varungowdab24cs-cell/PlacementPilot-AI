import pytest
from fastapi.testclient import TestClient

from backend.app.main import app
from backend.app.routers import chat
from backend.app.schemas.ai import TutorCompletion
from backend.app.services.groq_ai import (
    AIConfigurationError, AIProviderError, AIProviderRateLimitError, AIResponseError,
)
from backend.tests.test_ai_integration import _register


@pytest.mark.parametrize('failure,status', [
    (AIConfigurationError('Synthetic configuration failure'), 503),
    (AIProviderError('Synthetic provider timeout'), 503),
    (AIResponseError('Synthetic malformed provider output'), 502),
    (AIProviderRateLimitError(10), 429),
])
def test_known_provider_failure_rolls_back_messages_and_explicit_retry_saves_once(monkeypatch, failure, status):
    class Provider:
        error = failure

        def generate_tutor_response(self, **kwargs):
            if self.error:
                raise self.error
            return TutorCompletion(answer='Synthetic recovery reply', suggested_actions=[])
    provider = Provider()
    monkeypatch.setattr(chat, 'get_groq_service', lambda: provider)
    with TestClient(app) as client:
        headers = {'Authorization': f'Bearer {_register(client)}'}
        session = client.post('/chat/sessions', headers=headers, json={}).json()
        url = f"/chat/sessions/{session['id']}/messages"
        sent = client.post(url, headers=headers, json={'message': 'Synthetic draft', 'mode': 'hint'})
        assert sent.status_code == status
        assert 'Synthetic' not in sent.json()['detail']
        assert client.get(url, headers=headers).json() == []
        provider.error = None
        assert client.post(url, headers=headers, json={'message': 'Synthetic draft', 'mode': 'hint'}).status_code == 200
        assert [m['role'] for m in client.get(url, headers=headers).json()] == ['user', 'assistant']


def test_foreign_student_cannot_send_and_unauthenticated_access_is_rejected(monkeypatch):
    def forbidden_provider():
        raise AssertionError('Provider called for an unauthorized conversation')
    monkeypatch.setattr(chat, 'get_groq_service', forbidden_provider)
    with TestClient(app) as client:
        owner = {'Authorization': f'Bearer {_register(client)}'}
        other = {'Authorization': f'Bearer {_register(client)}'}
        session = client.post('/chat/sessions', headers=owner, json={}).json()
        url = f"/chat/sessions/{session['id']}/messages"
        assert client.post(url, headers=other, json={'message': 'Foreign message'}).status_code == 404
        assert client.get(url, headers=other).status_code == 404
        assert client.post(url, json={'message': 'Anonymous message'}).status_code == 401
        assert client.get(url, headers=owner).json() == []
