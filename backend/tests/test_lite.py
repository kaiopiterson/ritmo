import json
import httpx
from app import ai
from test_app import client, signup


def test_lite_consent_draft_and_outage(client, monkeypatch):
    signup(client)
    monkeypatch.setenv('AI_PROVIDER', 'lite')
    state = client.get('/state').json()
    assert state['ai_provider'] == 'lite'
    assert state['assistant_settings']['connection']['model'] == ai.LITE_MODEL
    body = {'message': 'Crie uma atividade para ler'}
    assert client.post('/assistant', json=body).status_code == 400
    body['use_ai'] = True
    calls = []

    def post(self, url, **kwargs):
        calls.append(url)
        assert kwargs['json']['model'] == ai.LITE_MODEL
        content = json.dumps({'reply': 'Proposta', 'registration': {'activities': [{'title': 'Ler'}]}})
        return httpx.Response(200, request=httpx.Request('POST', url), json={'message': {'content': content}})

    monkeypatch.setattr(httpx.Client, 'post', post)
    result = client.post('/assistant', json=body).json()
    assert result['registration']['draft']['activities'][0]['title'] == 'Ler'
    assert client.get('/state').json()['tasks'] == state['tasks']
    assert calls == ['http://host.docker.internal:11434/api/chat']
    result = client.post('/assistant', json={**body, 'surface': 'ideas'}).json()
    assert result['registration'] is None

    def unavailable(self, url, **kwargs):
        raise httpx.ConnectError('private error')

    monkeypatch.setattr(httpx.Client, 'post', unavailable)
    result = client.post('/assistant', json=body)
    assert result.status_code == 503 and 'private error' not in result.text
    assert client.get('/state').json()['tasks'] == state['tasks']
