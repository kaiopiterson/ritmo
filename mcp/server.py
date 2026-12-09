"""Local MCP bootstrap. Account tools are intentionally unavailable until OAuth is ready."""
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, Response

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)


@app.get('/health')
async def health():
    return {'status': 'ok', 'account_tools': 'unavailable', 'auth': 'not_configured'}


@app.post('/mcp')
async def mcp(request: Request):
    if int(request.headers.get('content-length', '0') or '0') > 32768:
        return JSONResponse({'error': 'request too large'}, status_code=413)
    try:
        message = await request.json()
    except ValueError:
        return JSONResponse({'jsonrpc': '2.0', 'id': None, 'error': {'code': -32700, 'message': 'Parse error'}}, status_code=400)
    if not isinstance(message, dict) or message.get('jsonrpc') != '2.0' or not isinstance(message.get('method'), str):
        return JSONResponse({'jsonrpc': '2.0', 'id': None, 'error': {'code': -32600, 'message': 'Invalid Request'}}, status_code=400)
    method = message['method']
    identifier = message.get('id')
    if identifier is None:
        return Response(status_code=202)
    if method == 'initialize':
        result = {'protocolVersion': '2025-03-26', 'capabilities': {'tools': {}},
                  'serverInfo': {'name': 'ritmo-mcp', 'version': '0.1.0'},
                  'instructions': 'A conexão com contas ainda não está disponível.'}
    elif method == 'tools/list':
        result = {'tools': []}
    elif method == 'ping':
        result = {}
    else:
        return JSONResponse({'jsonrpc': '2.0', 'id': identifier,
                             'error': {'code': -32601, 'message': 'Method not found'}})
    return JSONResponse({'jsonrpc': '2.0', 'id': identifier, 'result': result})
