from urllib.parse import parse_qs, urlsplit
import re

from app import main
from test_app import client, signup  # noqa: F401

HEADERS = {'X-Ritmo-Client': 'mcp'}
REDIRECT = 'https://chatgpt.com/connector_platform_oauth_redirect'
RESOURCE = 'https://mcp.cortexlab.software/mcp'
VERIFIER = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
CHALLENGE = 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'


def test_oauth_with_existing_login_and_scope_revoke(client, monkeypatch):
    monkeypatch.setenv('MCP_ENABLED', 'true')
    monkeypatch.setenv('APP_ORIGIN', 'https://ritmo.cortexlab.software')
    client.headers.pop('origin')
    signup(client)
    reg = client.post('/mcp/oauth/register', headers=HEADERS, json={'redirect_uris': [REDIRECT], 'client_name': 'ChatGPT'})
    assert reg.status_code == 201, reg.text
    client_id = reg.json()['client_id']
    params = {'client_id': client_id, 'redirect_uri': REDIRECT, 'response_type': 'code',
              'code_challenge': CHALLENGE, 'code_challenge_method': 'S256', 'resource': RESOURCE,
              'state': 'opaque-state', 'scope': 'ritmo:read ritmo:propose ritmo:write'}
    page = client.get('/mcp/oauth/authorize', params=params)
    assert page.status_code == 200, page.text
    # The browser must send the same-origin Origin on the consent form, while
    # keeping the authorization URL out of cross-origin referrers.
    assert page.headers['referrer-policy'] == 'same-origin'
    assert "form-action 'self' https://chatgpt.com https://claude.ai" in page.headers['content-security-policy']
    nonce = re.search(r'name="nonce" value="([^"]+)"', page.text).group(1)
    denied = client.post('/mcp/oauth/approve', data={'nonce': nonce}, headers={'Origin': 'https://evil.example'}, follow_redirects=False)
    assert denied.status_code == 403
    approved = client.post('/mcp/oauth/approve', data={'nonce': nonce}, headers={'Origin': 'https://ritmo.cortexlab.software'}, follow_redirects=False)
    assert approved.status_code == 303, approved.text
    returned = parse_qs(urlsplit(approved.headers['location']).query)
    assert returned['state'] == ['opaque-state']
    payload = {'grant_type': 'authorization_code', 'code': returned['code'][0], 'client_id': client_id,
               'redirect_uri': REDIRECT, 'code_verifier': VERIFIER, 'resource': RESOURCE}
    token_response = client.post('/mcp/oauth/token', headers=HEADERS, data=payload)
    assert token_response.status_code == 200, token_response.text
    assert client.post('/mcp/oauth/token', headers=HEADERS, data=payload).status_code == 400
    token = token_response.json()['access_token']
    refresh = token_response.json()['refresh_token']
    refresh_payload = {'grant_type': 'refresh_token', 'refresh_token': refresh, 'client_id': client_id, 'resource': RESOURCE}
    rotated = client.post('/mcp/oauth/token', headers=HEADERS, data=refresh_payload)
    assert rotated.status_code == 200, rotated.text
    assert client.post('/mcp/oauth/token', headers=HEADERS, data=refresh_payload).status_code == 400
    headers = {**HEADERS, 'Authorization': 'Bearer ' + token}
    assert client.post('/mcp/oauth/validate', headers=headers).status_code == 200
    result = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'propor_rotina_atividades', 'arguments': {
        'routine_name': 'Estudar', 'activities': [{'title': 'Ler', 'minutes': 30, 'break_minutes': 5}]}})
    assert result.status_code == 200, result.text
    assert client.get('/state').json()['routines'] == []
    proposal_id = result.json()['result']['id']
    confirm = {'tool': 'confirmar_proposta', 'arguments': {'proposal_id': proposal_id}}
    applied = client.post('/mcp/oauth/invoke', headers=headers, json=confirm)
    assert applied.status_code == 200, applied.text
    state = client.get('/state').json()
    assert len(state['routines']) == 1 and len(state['tasks']) == 1
    task = state['tasks'][0]
    assert task['title'] == 'Ler' and task['routine_id'] == state['routines'][0]['id']
    assert task['minutes'] == 30 and task['break_minutes'] == 5
    assert client.post('/mcp/oauth/invoke', headers=headers, json=confirm).json()['result']['replayed'] is True
    edit = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'propor_edicao_atividade',
        'arguments': {'task_id': task['id'], 'minutes': 20}})
    assert edit.status_code == 200, edit.text
    assert client.get('/state').json()['tasks'][0]['minutes'] == 30
    changed = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'confirmar_proposta',
        'arguments': {'proposal_id': edit.json()['result']['id']}})
    assert changed.status_code == 200, changed.text
    assert client.get('/state').json()['tasks'][0]['minutes'] == 20
    stale = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'propor_edicao_atividade',
        'arguments': {'task_id': task['id'], 'minutes': 25}})
    assert stale.status_code == 200
    web = {'X-Ritmo-Client': 'web', 'Origin': 'https://ritmo.cortexlab.software'}
    assert client.post('/tasks', headers=web, json={'title': 'Outra atividade'}).status_code == 200
    rejected = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'confirmar_proposta',
        'arguments': {'proposal_id': stale.json()['result']['id']}})
    assert rejected.status_code == 409
    assert next(t for t in client.get('/state').json()['tasks'] if t['id'] == task['id'])['minutes'] == 20
    rename = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'propor_edicao_rotina',
        'arguments': {'routine_id': state['routines'][0]['id'], 'name': 'Leitura'}})
    assert rename.status_code == 200
    assert client.get('/state').json()['routines'][0]['name'] == 'Estudar'
    renamed = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'confirmar_proposta',
        'arguments': {'proposal_id': rename.json()['result']['id']}})
    assert renamed.status_code == 200
    assert client.get('/state').json()['routines'][0]['name'] == 'Leitura'
    idea = {'request_id': '13723904-8056-465c-9a67-e297071f31d7', 'title': 'Uma ideia'}
    saved = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'salvar_ideia', 'arguments': idea})
    assert saved.status_code == 200, saved.text
    repeated = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'salvar_ideia', 'arguments': idea})
    assert repeated.json()['result']['replayed'] is True
    project = {'request_id': 'f12efb08-c87c-409c-9f82-9c9612665724', 'name': 'Livro',
               'outcome': 'Primeira versão', 'starts_on': '2026-12-09', 'due_on': '2027-03-09'}
    created = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'criar_projeto', 'arguments': project})
    assert created.status_code == 200, created.text
    project['due_on'] = '2026-01-01'
    invalid = client.post('/mcp/oauth/invoke', headers=headers, json={'tool': 'criar_projeto', 'arguments': project})
    assert invalid.status_code == 422
    connections = client.get('/mcp/oauth/connections').json()
    assert len(connections) == 1
    assert client.delete('/mcp/oauth/connections/' + connections[0]['id'], headers=web).status_code == 200
    assert client.post('/mcp/oauth/validate', headers=headers).status_code == 401
    assert client.post('/mcp/oauth/token', headers=HEADERS, data={**refresh_payload, 'refresh_token': rotated.json()['refresh_token']}).status_code == 400


def test_reject_untrusted_redirects_and_disabled_server(client, monkeypatch):
    client.headers.pop('origin')
    assert client.post('/mcp/oauth/register', headers=HEADERS, json={'redirect_uris': [REDIRECT]}).status_code == 404
    monkeypatch.setenv('MCP_ENABLED', 'true')
    response = client.post('/mcp/oauth/register', headers=HEADERS, json={'redirect_uris': ['https://evil.example/callback']})
    assert response.status_code == 400
