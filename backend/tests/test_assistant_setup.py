from types import SimpleNamespace
import httpx
import pytest
from openai import APIStatusError, APIConnectionError, APITimeoutError
from app import ai
from app.assistant_context import DEFAULT_GOAL, DEFAULT_PREFERENCES, DEFAULT_STARTER
from app.assistant_errors import explain
from test_app import client, signup, task
from test_assistant import encrypted, configure, KEY_A


def upstream(status, code=None, category=None):
    request = httpx.Request('POST', 'https://api.openai.com/v1/responses')
    response = httpx.Response(status, request=request)
    return APIStatusError('UPSTREAM-SECRET-DO-NOT-RETURN', response=response, body={'error': {'code': code, 'type': category, 'message': KEY_A}})


def test_context_and_starter_ready_without_overwriting_personal_fields(client):
    signup(client)
    settings = client.get('/assistant/settings').json()
    assert settings['goal'] == ''
    assert settings['defaults']['goal'] == DEFAULT_GOAL
    assert settings['defaults']['preferences'] == DEFAULT_PREFERENCES
    assert settings['defaults']['starter'] == DEFAULT_STARTER
    assert settings['context_ready'] is True
    context = client.get('/assistant/context').json()
    assert context['person']['goal'] == DEFAULT_GOAL
    assert context['person']['goal_source'] == 'ritmo_suggestion'
    client.put('/assistant/profile', json={'goal': 'Meu objetivo específico', 'preferences': 'Não trocar meu estilo', 'timezone': 'America/Sao_Paulo'})
    context = client.get('/assistant/context').json()
    assert context['person']['goal'] == 'Meu objetivo específico'
    assert context['person']['preferences'] == 'Não trocar meu estilo'
    assert context['person']['goal_source'] == 'personal'


@pytest.mark.parametrize(('status', 'code', 'category', 'expected'), [
    (401, 'invalid_api_key', None, 'openai_key_rejected'),
    (403, None, None, 'openai_access_denied'),
    (404, 'model_not_found', None, 'openai_model_unavailable'),
    (429, 'credit_balance_exhausted', 'insufficient_quota', 'openai_credits_exhausted'),
    (429, 'organization_spend_limit_exceeded', None, 'openai_spend_limit'),
    (429, 'project_spend_limit_exceeded', None, 'openai_spend_limit'),
    (429, 'insufficient_quota', None, 'openai_quota_unavailable'),
    (429, None, 'insufficient_quota', 'openai_quota_unavailable'),
    (429, 'slow_down', 'rate_limit_error', 'openai_rate_limit'),
    (400, 'unsupported_parameter', None, 'openai_model_configuration'),
    (503, 'server_is_overloaded', None, 'openai_temporarily_unavailable'),
])
def test_safe_error_explanations(status, code, category, expected):
    _, result_code, message = explain(upstream(status, code, category))
    assert result_code == expected
    assert KEY_A not in message and 'UPSTREAM-SECRET' not in message


def test_connection_and_timeout_have_different_explanations():
    request = httpx.Request('POST', 'https://api.openai.com/v1/responses')
    assert explain(APIConnectionError(request=request))[1] == 'openai_unreachable'
    assert explain(APITimeoutError(request=request))[1] == 'openai_timeout'


def test_api_check_requires_confirmation_and_avoids_personal_context(client, encrypted, monkeypatch):
    signup(client)
    configure(client)
    task(client, 'TAREFA-PRIVADA-NAO-ENVIAR')
    calls = []

    def respond(self, message, context, history):
        calls.append({'context': context, 'history': history, 'key': self.api_key})
        return ai.AssistantReply(reply='Disponível.')

    monkeypatch.setattr(ai.OpenAIProvider, 'respond', respond)
    assert client.post('/assistant/connection/check', json={}).status_code == 400
    assert calls == []
    response = client.post('/assistant/connection/check', json={'confirm_api_request': True})
    assert response.status_code == 200 and response.json()['ok'] is True
    assert calls[0]['key'] == KEY_A
    assert calls[0]['context']['tasks'] == [] and 'person' not in calls[0]['context']
    assert calls[0]['history'] == []
    assert KEY_A not in response.text
    assert client.get('/state').json()['assistant_messages'] == []
    assert client.get('/state').json()['tasks'][0]['status'] == 'pending'


def test_api_check_reports_failure_without_claiming_connection(client, encrypted, monkeypatch, caplog):
    signup(client)
    configure(client)

    def fail(*args):
        raise upstream(401, 'invalid_api_key')

    monkeypatch.setattr(ai.OpenAIProvider, 'respond', fail)
    response = client.post('/assistant/connection/check', json={'confirm_api_request': True})
    assert response.status_code == 424
    assert response.headers['X-Ritmo-AI-Error'] == 'openai_key_rejected'
    assert KEY_A not in response.text and KEY_A not in caplog.text
    assert 'UPSTREAM-SECRET' not in response.text + caplog.text


def test_chat_quota_error_is_specific_and_does_not_change_agenda(client, encrypted, monkeypatch):
    signup(client)
    configure(client)
    task(client)

    def fail(*args):
        raise upstream(429, 'credit_balance_exhausted', 'insufficient_quota')

    monkeypatch.setattr(ai.OpenAIProvider, 'respond', fail)
    response = client.post('/assistant', json={'message': 'Organize meu dia', 'use_ai': True})
    assert response.status_code == 424
    assert response.headers['X-Ritmo-AI-Error'] == 'openai_credits_exhausted'
    assert 'créditos' in response.json()['detail']
    state = client.get('/state').json()
    assert state['tasks'][0]['scheduled_at'] is None and state['assistant_messages'] == []


def test_check_without_api_configuration_is_actionable(client):
    signup(client)
    response = client.post('/assistant/connection/check', json={'confirm_api_request': True})
    assert response.status_code == 409
    assert response.headers['X-Ritmo-AI-Error'] == 'connection_not_configured'
