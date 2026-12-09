"""OAuth and account operations for the independently hosted MCP gateway."""
import hashlib
import html
import os
import time
from urllib.parse import parse_qs, urlencode

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlmodel import Session, select

from . import mcp_adapter, mcp_clients, mcp_consent, mcp_tokens
from .mcp_authorization import exchange_code
from .mcp_clients import McpClient
from .models import LoginSession, User

RESOURCE = 'https://mcp.cortexlab.software/mcp'
ISSUER = 'https://mcp.cortexlab.software'
AUTHORIZE = 'https://ritmo.cortexlab.software/api/mcp/oauth/authorize'
READ = 'ritmo:read'
PROPOSE = 'ritmo:propose'
WRITE = 'ritmo:write'


def enabled():
    return os.getenv('MCP_ENABLED', '').lower() == 'true'


def create_router(db_session, current_user, throttle, check_schedule):
    router = APIRouter(prefix='/mcp/oauth')

    def require_enabled():
        if not enabled():
            raise HTTPException(404, 'Integração indisponível')

    def session_identity(request, db):
        raw = request.cookies.get('ritmo_session', '')
        digest = hashlib.sha256(raw.encode()).hexdigest()
        session = db.get(LoginSession, digest)
        if not raw or not session or session.expires <= time.time():
            return None, None
        return db.get(User, session.user_id), digest

    @router.get('/.well-known/oauth-authorization-server')
    def metadata():
        require_enabled()
        return {'issuer': ISSUER, 'authorization_endpoint': AUTHORIZE,
                'token_endpoint': ISSUER + '/token', 'registration_endpoint': ISSUER + '/register',
                'response_types_supported': ['code'], 'grant_types_supported': ['authorization_code', 'refresh_token'],
                'token_endpoint_auth_methods_supported': ['none'], 'code_challenge_methods_supported': ['S256'],
                'scopes_supported': [READ, PROPOSE, WRITE]}

    @router.post('/register')
    async def register(request: Request, db: Session = Depends(db_session)):
        require_enabled()
        throttle(('mcp-register-global',), 120)
        try:
            body = await request.json()
            if not isinstance(body, dict) or body.get('token_endpoint_auth_method', 'none') != 'none':
                raise ValueError()
            if set(body.get('grant_types', ['authorization_code'])) - {'authorization_code', 'refresh_token'}:
                raise ValueError()
            client = mcp_clients.register(db, body.get('client_name', 'Conector MCP'), body.get('redirect_uris'))
        except (ValueError, TypeError):
            raise HTTPException(400, 'Cliente ou retorno inválido') from None
        db.commit()
        return JSONResponse({'client_id': client.id, 'client_name': client.name,
                             'redirect_uris': body['redirect_uris'], 'grant_types': ['authorization_code', 'refresh_token'],
                             'response_types': ['code'], 'token_endpoint_auth_method': 'none'}, status_code=201)

    @router.get('/authorize', response_class=HTMLResponse)
    def authorize(request: Request, db: Session = Depends(db_session)):
        require_enabled()
        throttle(('mcp-authorize-global',), 300)
        q = request.query_params
        if any(len(q.getlist(key)) != 1 for key in ('client_id', 'redirect_uri', 'response_type',
                'code_challenge', 'code_challenge_method', 'resource', 'state', 'scope')):
            raise HTTPException(400, 'Solicitação incompleta ou duplicada')
        client = db.get(McpClient, q['client_id'])
        scopes = q['scope'].split()
        if (not mcp_clients.redirect_registered(client, q['redirect_uri']) or q['response_type'] != 'code'
                or q['code_challenge_method'] != 'S256' or q['resource'] != RESOURCE
                or not scopes or not set(scopes) <= mcp_tokens.ALLOWED_SCOPES):
            raise HTTPException(400, 'Solicitação de autorização inválida')
        user, session_id = session_identity(request, db)
        page_headers = {'Content-Security-Policy': "default-src 'none'; form-action 'self' https://chatgpt.com https://claude.ai; base-uri 'none'; frame-ancestors 'none'",
                        'Referrer-Policy': 'same-origin', 'X-Frame-Options': 'DENY'}
        if not user:
            return HTMLResponse('<h1>Conectar ao Ritmo</h1><p>Entre na sua conta Ritmo em outra aba e volte aqui.</p>'
                                '<p><a href="https://ritmo.cortexlab.software/" target="_blank" rel="noopener">Abrir Ritmo</a></p>'
                                '<p><a href="">Continuar após entrar</a></p>', status_code=401, headers=page_headers)
        try:
            nonce = mcp_consent.prepare(db, user.id, session_id, client.id, q['redirect_uri'],
                                        RESOURCE, scopes, q['code_challenge'], q['state'])
        except ValueError:
            raise HTTPException(400, 'Solicitação inválida') from None
        db.commit()
        descriptions = {READ: 'Consultar rotinas, tarefas, ideias e projetos',
                        PROPOSE: 'Preparar propostas de atividades para revisão no Ritmo',
                        WRITE: 'Criar ideias e projetos quando solicitado'}
        names = ', '.join(descriptions[s] for s in scopes)
        # Escape every value that originated in a client or account.
        return HTMLResponse('<!doctype html><html lang="pt-BR"><meta name="viewport" content="width=device-width">'
            '<title>Autorizar conexão · Ritmo</title><h1>Autorizar conexão</h1>'
            f'<p>Conta: {html.escape(user.email)}</p><p>Cliente informado: {html.escape(client.name)}</p>'
            f'<p>Retorno: {html.escape(q["redirect_uri"])}</p><p>Permissões: {html.escape(names)}</p>'
            '<p>Atividades e rotinas exigem confirmação explícita no ChatGPT ou no Ritmo. Ideias e projetos podem ser criados diretamente. Conversas e gravações não são compartilhadas.</p>'
            f'<form action="/api/mcp/oauth/approve" method="post"><input type="hidden" name="nonce" value="{html.escape(nonce, quote=True)}">'
            '<button type="submit">Autorizar conexão</button></form><p>Para cancelar, feche esta janela.</p></html>', headers=page_headers)

    @router.post('/approve')
    async def approve(request: Request, db: Session = Depends(db_session)):
        require_enabled()
        if request.headers.get('origin') != 'https://ritmo.cortexlab.software':
            raise HTTPException(403, 'Origem inválida')
        user, session_id = session_identity(request, db)
        if not user:
            raise HTTPException(401, 'Entre na conta Ritmo')
        form = parse_qs((await request.body()).decode('utf-8'), keep_blank_values=True)
        if set(form) != {'nonce'} or len(form['nonce']) != 1:
            raise HTTPException(400, 'Pedido inválido')
        result = mcp_consent.approve(db, user.id, session_id, form['nonce'][0])
        if not result:
            raise HTTPException(400, 'Pedido expirado ou inválido')
        db.commit()
        return RedirectResponse(result['redirect_uri'] + '?' + urlencode({'code': result['code'], 'state': result['state']}), status_code=303)

    @router.post('/token')
    async def token(request: Request, db: Session = Depends(db_session)):
        require_enabled()
        throttle(('mcp-token-global',), 300)
        try:
            fields = parse_qs((await request.body()).decode('utf-8'), keep_blank_values=True)
            if len(fields.get('grant_type', [])) != 1:
                raise ValueError()
            grant = fields['grant_type'][0]
            required = (('grant_type', 'code', 'client_id', 'redirect_uri', 'code_verifier', 'resource')
                        if grant == 'authorization_code' else
                        ('grant_type', 'refresh_token', 'client_id', 'resource') if grant == 'refresh_token' else ())
            if not required or any(len(fields.get(key, [])) != 1 for key in required):
                raise ValueError()
            values = {key: fields[key][0] for key in required}
            client = db.get(McpClient, values['client_id'])
            if values['resource'] != RESOURCE or not client:
                raise ValueError()
            if grant == 'authorization_code':
                if not mcp_clients.redirect_registered(client, values['redirect_uri']):
                    raise ValueError()
                result = exchange_code(db, values['code'], values['client_id'], values['redirect_uri'], RESOURCE, values['code_verifier'])
            else:
                result = mcp_tokens.refresh(db, values['refresh_token'], values['client_id'], RESOURCE)
            if not result:
                raise ValueError()
        except (ValueError, UnicodeDecodeError):
            return JSONResponse({'error': 'invalid_grant'}, status_code=400)
        db.commit()
        return JSONResponse(result, headers={'Cache-Control': 'no-store', 'Pragma': 'no-cache'})

    class Invocation(BaseModel):
        model_config = ConfigDict(extra='forbid')
        tool: str = Field(max_length=100)
        arguments: dict = Field(default_factory=dict)

    @router.post('/validate')
    def validate(request: Request, db: Session = Depends(db_session)):
        require_enabled()
        header = request.headers.get('authorization', '')
        if not header.startswith('Bearer '):
            raise HTTPException(401, 'Autorização necessária')
        raw = header[7:]
        if not any(mcp_tokens.verify(db, raw, RESOURCE, scope) for scope in (READ, PROPOSE, WRITE)):
            raise HTTPException(401, 'Autorização inválida ou expirada')
        return {'ok': True}

    @router.post('/invoke')
    def invoke(body: Invocation, request: Request, db: Session = Depends(db_session)):
        require_enabled()
        token = request.headers.get('authorization', '')
        if not token.startswith('Bearer '):
            raise HTTPException(401, 'Autorização necessária')
        scope = (PROPOSE if body.tool in ('propor_rotina_atividades', 'propor_edicao_atividade', 'propor_edicao_rotina') else
                 WRITE if body.tool in ('salvar_ideia', 'criar_projeto', 'confirmar_proposta') else READ)
        user_id = mcp_tokens.verify(db, token[7:], RESOURCE, scope)
        if not user_id:
            raise HTTPException(401, 'Autorização inválida ou expirada')
        user = db.exec(select(User).where(User.id == user_id).with_for_update()).first()
        if not user:
            raise HTTPException(401, 'Conta indisponível')
        throttle(('mcp-user', user.id), 120)
        actions = {'listar_rotinas': mcp_adapter.list_routines, 'listar_ideias': mcp_adapter.list_ideas,
                   'listar_projetos': mcp_adapter.list_projects, 'listar_atividades': mcp_adapter.list_tasks}
        if body.tool in actions:
            if body.arguments:
                raise HTTPException(400, 'Argumentos inválidos')
            return {'result': actions[body.tool](db, user)}
        try:
            if body.tool == 'propor_rotina_atividades':
                return {'result': mcp_adapter.propose_registration(db, user, body.arguments)}
            if body.tool == 'propor_edicao_atividade':
                return {'result': mcp_adapter.propose_task_edit(db, user, body.arguments, check_schedule)}
            if body.tool == 'propor_edicao_rotina':
                return {'result': mcp_adapter.propose_routine_edit(db, user, body.arguments)}
            if body.tool == 'confirmar_proposta':
                return {'result': mcp_adapter.confirm_proposal(db, user, body.arguments, check_schedule)}
            if body.tool == 'salvar_ideia':
                return {'result': mcp_adapter.save_idea(db, user, body.arguments)}
            if body.tool == 'criar_projeto':
                return {'result': mcp_adapter.create_project(db, user, body.arguments)}
        except ValidationError:
            raise HTTPException(422, 'Confira os dados informados.') from None
        raise HTTPException(404, 'Ferramenta inexistente')

    @router.get('/connections')
    def connections(db: Session = Depends(db_session), user: User = Depends(current_user)):
        require_enabled()
        rows = db.exec(select(mcp_tokens.McpRefreshToken).where(mcp_tokens.McpRefreshToken.user_id == user.id,
            mcp_tokens.McpRefreshToken.revoked == False, mcp_tokens.McpRefreshToken.expires > time.time())).all()  # noqa: E712
        return [{'id': row.grant_id, 'scope': row.scope, 'expires': row.expires,
                 'client': (client.name if (client := db.get(McpClient, row.client_id)) else 'Conexão MCP')}
                for row in rows]

    @router.delete('/connections/{identifier}')
    def revoke(identifier: str, db: Session = Depends(db_session), user: User = Depends(current_user)):
        require_enabled()
        row = db.exec(select(mcp_tokens.McpRefreshToken).where(mcp_tokens.McpRefreshToken.grant_id == identifier,
            mcp_tokens.McpRefreshToken.user_id == user.id, mcp_tokens.McpRefreshToken.revoked == False)).first()  # noqa: E712
        if not row:
            raise HTTPException(404, 'Conexão não encontrada')
        mcp_tokens.revoke_grant(db, user.id, identifier)
        db.commit()
        return {'ok': True}

    return router
