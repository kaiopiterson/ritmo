import importlib.util
import json
from pathlib import Path

from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient


def load_gateway():
    path = Path(__file__).resolve().parents[2] / 'mcp' / 'server.py'
    spec = importlib.util.spec_from_file_location('ritmo_mcp_gateway', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_gateway_requires_auth_and_forwards_only_declared_tools(monkeypatch):
    gateway = load_gateway()

    async def fake_forward(path, method='GET', data=None, headers=None):
        if path == 'validate':
            return JSONResponse({'ok': True} if headers.get('Authorization') == 'Bearer valid' else {},
                                status_code=200 if headers.get('Authorization') == 'Bearer valid' else 401)
        if path == 'invoke':
            values = json.loads(data)
            return JSONResponse({'result': {'tool': values['tool']}})
        return JSONResponse({}, status_code=404)

    monkeypatch.setattr(gateway, 'forward', fake_forward)
    client = TestClient(gateway.app)
    init = {'jsonrpc': '2.0', 'id': 1, 'method': 'initialize', 'params': {'protocolVersion': '2025-03-26'}}
    denied = client.post('/mcp', json=init)
    assert denied.status_code == 401 and 'resource_metadata=' in denied.headers['www-authenticate']
    assert client.post('/mcp', json=init, headers={'Authorization': 'Bearer bad'}).status_code == 401
    headers = {'Authorization': 'Bearer valid'}
    assert client.post('/mcp', json=init, headers=headers).json()['result']['serverInfo']['name'] == 'ritmo-mcp'
    tools = client.post('/mcp', json={'jsonrpc': '2.0', 'id': 2, 'method': 'tools/list'}, headers=headers).json()['result']['tools']
    assert {'salvar_ideia', 'criar_projeto', 'propor_rotina_atividades'} <= {tool['name'] for tool in tools}
    confirmation = next(tool for tool in tools if tool['name'] == 'confirmar_proposta')
    assert confirmation['annotations']['readOnlyHint'] is False
    assert confirmation['securitySchemes'][0]['scopes'] == ['ritmo:write']
    assert {'propor_edicao_atividade', 'propor_edicao_rotina'} <= {tool['name'] for tool in tools}
    bad = client.post('/mcp', json={'jsonrpc': '2.0', 'id': 3, 'method': 'tools/call', 'params': {'name': 'raw_sql'}}, headers=headers)
    assert bad.json()['error']['code'] == -32602
    call = {'jsonrpc': '2.0', 'id': 4, 'method': 'tools/call', 'params': {'name': 'listar_ideias', 'arguments': {}}}
    assert 'listar_ideias' in client.post('/mcp', json=call, headers=headers).json()['result']['content'][0]['text']
