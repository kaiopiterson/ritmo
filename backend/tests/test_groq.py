import json
from types import SimpleNamespace
import httpx
import pytest
from openai import APIStatusError
from sqlmodel import Session, select
from app import ai, main
from app.assistant_budget import reserve
from app.assistant_errors import InvalidAssistantResponse, explain
from app.models import AssistantBudget
from test_app import client, signup, task
from test_assistant import encrypted, configure


@pytest.fixture
def groq(client, monkeypatch):
    monkeypatch.setenv('AI_PROVIDER', 'groq')
    monkeypatch.setenv('GROQ_API_KEY', 'gsk_TEST_SECRET_NEVER_RETURN')
    for name, value in [('AI_GLOBAL_RPM', '20'), ('AI_GLOBAL_RPD', '800'), ('AI_USER_RPM', '5'), ('AI_USER_RPD', '50')]:
        monkeypatch.setenv(name, value)
    return client


def test_platform_overrides_personal_and_local_settings(client, encrypted, monkeypatch):
    signup(client)
    configure(client)
    monkeypatch.setenv('AI_PROVIDER', 'groq')
    monkeypatch.setenv('GROQ_API_KEY', 'gsk_TEST_SECRET_NEVER_RETURN')
    for operation in [lambda: None, lambda: client.delete('/assistant/connection')]:
        operation()
        settings = client.get('/assistant/settings')
        assert settings.json()['connection']['source'] == 'platform'
        assert settings.json()['connection']['provider'] == 'groq'
        assert settings.json()['connection']['masked_key'] is None
        assert 'gsk_' not in settings.text
        assert settings.json()['defaults']['model'] == ai.GROQ_MODEL
    assert client.put('/assistant/connection', json={'api_key': 'sk-fictitious-' + 'x'*30}).status_code == 409


def test_consent_missing_key_and_no_openai_fallback(groq, monkeypatch):
    signup(groq)
    monkeypatch.setattr(ai.OpenAIProvider, 'respond', lambda *args: pytest.fail('OpenAI called'))
    assert groq.post('/assistant', json={'message': 'Olá'}).status_code == 400
    monkeypatch.delenv('GROQ_API_KEY')
    response = groq.post('/assistant', json={'message': 'Olá', 'use_ai': True})
    assert response.status_code == 503 and response.headers['X-Ritmo-AI-Error'] == 'platform_not_configured'
    assert 'administrador' in response.text


def test_context_isolation_and_proposal_requires_confirmation(groq, monkeypatch):
    signup(groq)
    private = task(groq, 'Privado de Ana')
    groq.post('/assistant', json={'message': 'Comando local não deve chamar IA'})
    groq.post('/auth/logout', json={})
    signup(groq, 'b@example.com')
    own = task(groq, 'Minha atividade')
    calls = []
    def respond(self, message, context, history):
        calls.append((context, history))
        return ai.AssistantReply(reply='Proponho iniciar.')
    monkeypatch.setattr(ai.GroqProvider, 'respond', respond)
    response = groq.post('/assistant', json={'message': 'Iniciar minha atividade', 'use_ai': True})
    assert response.status_code == 200, response.text
    assert response.json()['proposal'] is None
    assert private['id'] not in json.dumps(calls)
    state = groq.get('/state').json()
    assert state['timer']['running'] is False
    assert state['tasks'][0]['status'] == 'pending'


def test_persistent_limits_and_failed_calls_count(groq, monkeypatch):
    signup(groq)
    monkeypatch.setenv('AI_USER_RPM', '1')
    def fail(*args):
        raise RuntimeError('gsk_TEST_SECRET_NEVER_RETURN')
    monkeypatch.setattr(ai.GroqProvider, 'respond', fail)
    first = groq.post('/assistant', json={'message': 'Olá', 'use_ai': True})
    assert first.status_code == 503 and 'SECRET' not in first.text
    main.attempts.clear()  # Memory reset does not reset persistent provider budget.
    second = groq.post('/assistant', json={'message': 'Olá', 'use_ai': True})
    assert second.status_code == 429 and second.headers['X-Ritmo-AI-Error'] == 'ritmo_shared_limit'
    assert int(second.headers['Retry-After']) > 0
    with Session(main.engine) as db:
        assert all(row.used == 1 for row in db.exec(select(AssistantBudget)).all())


def test_global_and_daily_quota_cross_accounts(groq, monkeypatch):
    monkeypatch.setenv('AI_GLOBAL_RPD', '1')
    reserve(main.engine, 'user-a')
    with pytest.raises(main.HTTPException) as error:
        reserve(main.engine, 'user-b')
    assert error.value.status_code == 429
    with Session(main.engine) as db:
        assert len(db.exec(select(AssistantBudget)).all()) == 4  # Second reservation rolled back entirely.


def test_connection_check_requires_explicit_request_without_personal_context(groq, monkeypatch):
    signup(groq)
    task(groq, 'PRIVATE')
    calls = []
    def respond(self, message, context, history):
        calls.append((context, history))
        return ai.AssistantReply(reply='Disponível.')
    monkeypatch.setattr(ai.GroqProvider, 'respond', respond)
    assert groq.post('/assistant/connection/check', json={}).status_code == 400
    assert not calls
    assert groq.post('/assistant/connection/check', json={'confirm_api_request': True}).status_code == 200
    assert calls[0][0]['tasks'] == [] and calls[0][1] == []
    assert 'person' not in calls[0][0]


def test_groq_transport_is_fixed_and_structured(monkeypatch):
    calls = []
    monkeypatch.setenv('GROQ_API_KEY', 'gsk_FAKE')
    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(choices=[SimpleNamespace(finish_reason='stop', message=SimpleNamespace(content=json.dumps({'reply': 'Uma próxima ação.', 'action': 'none', 'task_id': None, 'delay_minutes': 30})))])
    def factory(**kwargs):
        assert kwargs['base_url'] == 'https://api.groq.com/openai/v1'
        assert kwargs['max_retries'] == 0
        return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(ai, 'OpenAI', factory)
    result = ai.GroqProvider().respond('Olá', {'tasks': [{'id': str(i)} for i in range(50)]}, [{'role': 'user', 'content': 'a'*2000}]*10)
    assert result.reply == 'Uma próxima ação.'
    assert calls[0]['response_format']['json_schema']['strict'] is True
    assert len(calls[0]['messages']) == 9
    assert len(json.loads(calls[0]['messages'][1]['content'].split('\n', 1)[1])['tasks']) == 30
    assert len(calls[0]['messages'][2]['content']) == 1200


@pytest.mark.parametrize('content,finish', [('not json', 'stop'), ('{}', 'stop'), ('{}', 'length')])
def test_invalid_response_never_executes_action(monkeypatch, content, finish):
    monkeypatch.setenv('GROQ_API_KEY', 'gsk_FAKE')
    fake = SimpleNamespace(choices=[SimpleNamespace(finish_reason=finish, message=SimpleNamespace(content=content))])
    monkeypatch.setattr(ai, 'OpenAI', lambda **kwargs: SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **kwargs: fake))))
    with pytest.raises(InvalidAssistantResponse):
        ai.GroqProvider().respond('Olá', {'tasks': []}, [])


@pytest.mark.parametrize('status,code', [(401, 'groq_configuration'), (429, 'groq_rate_limit'), (503, 'groq_unavailable')])
def test_safe_central_errors(status, code):
    error = APIStatusError('gsk_SECRET', response=httpx.Response(status, request=httpx.Request('POST', 'https://api.groq.com')), body={'message': 'gsk_SECRET'})
    result = explain(error, 'groq')
    assert result[1] == code
    assert 'gsk_SECRET' not in result[2] and 'OpenAI' not in result[2]
