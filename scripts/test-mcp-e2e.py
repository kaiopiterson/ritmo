"""Run only against disposable API and MCP containers with test-only data."""
import json
import os
import re
import uuid
from urllib.parse import parse_qs, urlsplit

import httpx

api = os.environ['RITMO_TEST_API']
gateway = os.environ['RITMO_TEST_MCP']
resource = 'https://mcp.cortexlab.software/mcp'
redirect = 'https://chatgpt.com/connector_platform_oauth_redirect'
challenge = 'E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM'
verifier = 'dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk'
web = {'X-Ritmo-Client': 'web', 'Origin': 'https://ritmo.cortexlab.software'}
ritmo = httpx.Client(base_url=api, headers=web, follow_redirects=False)
outside = httpx.Client(base_url=gateway)


def checked(response, status=200):
    assert response.status_code == status, (response.status_code, response.text[:500])
    return response


def rpc(token, name, arguments=None):
    payload = {'jsonrpc': '2.0', 'id': str(uuid.uuid4()), 'method': 'tools/call',
               'params': {'name': name, 'arguments': arguments or {}}}
    result = checked(outside.post('/mcp', json=payload, headers={'Authorization': 'Bearer ' + token})).json()['result']
    assert not result.get('isError'), result
    return json.loads(result['content'][0]['text'])['result']


checked(ritmo.post('/auth/register', json={'accept_terms_version': 1, 'email': 'qa@example.com',
    'password': 'senha-de-teste-123', 'name': 'Pessoa de teste'}))
checked(outside.get('/.well-known/oauth-protected-resource/mcp'))
metadata = checked(outside.get('/.well-known/oauth-authorization-server')).json()
assert metadata['issuer'] == 'https://mcp.cortexlab.software'
assert outside.post('/mcp', json={'jsonrpc': '2.0', 'id': 1, 'method': 'initialize'}).status_code == 401
registration = checked(outside.post('/register', json={'client_name': 'Teste', 'redirect_uris': [redirect],
    'token_endpoint_auth_method': 'none', 'grant_types': ['authorization_code', 'refresh_token']}), 201).json()
client_id = registration['client_id']
params = {'client_id': client_id, 'redirect_uri': redirect, 'response_type': 'code', 'scope': 'ritmo:read ritmo:propose ritmo:write',
          'state': 'test-state', 'resource': resource, 'code_challenge': challenge, 'code_challenge_method': 'S256'}
page = checked(ritmo.get('/mcp/oauth/authorize', params=params)).text
nonce = re.search(r'name="nonce" value="([^"]+)"', page).group(1)
approved = checked(ritmo.post('/mcp/oauth/approve', data={'nonce': nonce}), 303)
returned = parse_qs(urlsplit(approved.headers['location']).query)
assert returned['state'] == ['test-state']
code = returned['code'][0]
token_request = {'grant_type': 'authorization_code', 'client_id': client_id, 'redirect_uri': redirect,
                 'resource': resource, 'code': code, 'code_verifier': verifier}
tokens = checked(outside.post('/token', data=token_request)).json()
assert outside.post('/token', data=token_request).status_code == 400
access = tokens['access_token']
headers = {'Authorization': 'Bearer ' + access}
init = checked(outside.post('/mcp', headers=headers, json={'jsonrpc': '2.0', 'id': 1, 'method': 'initialize',
    'params': {'protocolVersion': '2025-03-26', 'capabilities': {}, 'clientInfo': {'name': 'integration-test', 'version': '1'}}})).json()
assert init['result']['serverInfo']['name'] == 'ritmo-mcp'
idea = {'request_id': str(uuid.uuid4()), 'title': 'Ideia de teste'}
assert not rpc(access, 'salvar_ideia', idea)['replayed']
assert rpc(access, 'salvar_ideia', idea)['replayed']
assert any(item['title'] == 'Ideia de teste' for item in rpc(access, 'listar_ideias'))
other = httpx.Client(base_url=api, headers=web)
checked(other.post('/auth/register', json={'accept_terms_version': 1, 'email': 'outra@example.com',
    'password': 'senha-de-teste-456', 'name': 'Outra conta'}))
checked(other.post('/ideas', json={'request_id': str(uuid.uuid4()), 'title': 'Ideia privada de outra conta'}))
assert all(item['title'] != 'Ideia privada de outra conta' for item in rpc(access, 'listar_ideias'))
project = {'request_id': str(uuid.uuid4()), 'name': 'Projeto de teste', 'outcome': 'Resultado',
           'starts_on': '2026-12-09', 'due_on': '2027-03-09'}
rpc(access, 'criar_projeto', project)
assert any(item['name'] == 'Projeto de teste' for item in rpc(access, 'listar_projetos'))
rpc(access, 'propor_rotina_atividades', {'routine_name': 'Rotina de teste', 'activities': [{'title': 'Passo', 'minutes': 30}]})
state = checked(ritmo.get('/state')).json()
assert not state['routines'] and not state['tasks']
pending = state['assistant_registration']
checked(ritmo.post('/assistant/registrations/' + pending['id'] + '/confirm', json=pending['draft']))
assert len(checked(ritmo.get('/state')).json()['tasks']) == 1
rotation = checked(outside.post('/token', data={'grant_type': 'refresh_token', 'client_id': client_id,
    'resource': resource, 'refresh_token': tokens['refresh_token']})).json()
connections = checked(ritmo.get('/mcp/oauth/connections')).json()
assert len(connections) == 1
assert other.delete('/mcp/oauth/connections/' + connections[0]['id']).status_code == 404
checked(ritmo.delete('/mcp/oauth/connections/' + connections[0]['id']))
assert outside.post('/token', data={'grant_type': 'refresh_token', 'client_id': client_id,
    'resource': resource, 'refresh_token': rotation['refresh_token']}).status_code == 400
assert outside.post('/mcp', json={'jsonrpc': '2.0', 'id': 1, 'method': 'ping'},
                    headers={'Authorization': 'Bearer ' + rotation['access_token']}).status_code == 401
print('MCP OAuth and tools: isolated end-to-end flow passed.')
