"""Smoke test for HTTPS, secure authentication and CSRF on the public route.

Creates an isolated QA account; password and session stay only in memory.
"""
import http.cookiejar
import json
import secrets
import urllib.error
import urllib.request
from uuid import uuid4

origin = 'https://ritmo.cortexlab.software'
jar = http.cookiejar.CookieJar()
client = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def request(path, data=None, request_origin=origin):
    headers = {'User-Agent': 'Ritmo-deployment-check', 'Origin': request_origin, 'X-Ritmo-Client': 'web'}
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(origin + path, data=json.dumps(data).encode() if data is not None else None, headers=headers)
    return client.open(req, timeout=25)


assert request('/').status == 200
assert json.load(request('/api/health')) == {'status': 'ok'}
assert json.load(request('/manifest.webmanifest'))['short_name'] == 'Ritmo'
credentials = {'email': f'qa-externo-{uuid4().hex}@example.invalid', 'name': 'Teste HTTPS', 'password': secrets.token_urlsafe(32)}
registered = request('/api/auth/register', credentials)
cookie_header = registered.headers.get('Set-Cookie', '')
assert 'Secure' in cookie_header and 'HttpOnly' in cookie_header and 'SameSite=strict' in cookie_header
assert json.load(request('/api/state'))['user']['email'] == credentials['email']
try:
    request('/api/auth/logout', {}, 'https://origem-invalida.example')
    raise AssertionError('Origem incorreta foi aceita')
except urllib.error.HTTPError as error:
    assert error.code == 403
assert request('/api/auth/logout', {}).status == 200
try:
    request('/api/state')
    raise AssertionError('Sessao continuou valida depois do logout')
except urllib.error.HTTPError as error:
    assert error.code == 401
assert request('/api/auth/login', credentials).status == 200
assert request('/api/auth/logout', {}).status == 200
print('HTTPS publico, health, manifesto, cadastro, login, cookie Secure/HttpOnly/SameSite, CSRF e logout: OK')
