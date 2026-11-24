"""Google OIDC: code + PKCE, browser-bound state, explicit account linking."""
import base64
import hashlib
import logging
import os
import re
import secrets
import time
from urllib.parse import urlencode, urlsplit

import httpx
import requests
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import RedirectResponse
from google.auth.transport.requests import Request as GoogleRequest
from google.oauth2 import id_token
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from . import account_terms
from .models import GoogleAuthFlow, GoogleIdentity, LoginSession, Timer, User

COOKIE = 'ritmo_google_flow'
TTL = 600
AUTHORIZE = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN = 'https://oauth2.googleapis.com/token'


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def origin():
    value = os.getenv('APP_ORIGIN', 'http://localhost:3210').rstrip('/')
    url = urlsplit(value)
    if (url.scheme != 'https' and not (url.scheme == 'http' and url.hostname in ('localhost', '127.0.0.1', '::1'))) or not url.netloc or url.username or url.password or url.query or url.fragment or url.path:
        raise ValueError('Invalid configured origin')
    return value


def enabled():
    try:
        origin()
        return bool(re.fullmatch(r'[A-Za-z0-9_-]+\.apps\.googleusercontent\.com', os.getenv('GOOGLE_CLIENT_ID', ''))
                    and len(os.getenv('GOOGLE_CLIENT_SECRET', '')) >= 10)
    except ValueError:
        return False


def clear_cookie(response):
    response.delete_cookie(COOKIE, path='/', secure=os.getenv('COOKIE_SECURE', 'false').lower() == 'true', httponly=True, samesite='lax')


class RedactCallback(logging.Filter):
    def filter(self, record):
        if isinstance(record.args, tuple) and len(record.args) >= 3 and isinstance(record.args[2], str) and '/auth/google/callback' in record.args[2]:
            args = list(record.args)
            args[2] = args[2].split('?')[0]
            record.args = tuple(args)
        return True


logging.getLogger('uvicorn.access').addFilter(RedactCallback())


def verify_code(code, flow):
    """No token is stored; Google's library checks signature, audience, issuer/expiry."""
    with httpx.Client(timeout=10, follow_redirects=False) as client:
        response = client.post(TOKEN, data={'code': code, 'client_id': os.environ['GOOGLE_CLIENT_ID'],
            'client_secret': os.environ['GOOGLE_CLIENT_SECRET'], 'redirect_uri': origin() + '/api/auth/google/callback',
            'grant_type': 'authorization_code', 'code_verifier': flow.code_verifier})
        response.raise_for_status()
        token = response.json().get('id_token')
    if not isinstance(token, str) or len(token) > 16384:
        raise ValueError('Invalid token')
    with requests.Session() as session:
        transport = GoogleRequest(session=session)

        def bounded_request(url, method='GET', **kwargs):
            kwargs['timeout'] = 10
            return transport(url, method=method, **kwargs)

        claims = id_token.verify_oauth2_token(token, bounded_request, os.environ['GOOGLE_CLIENT_ID'])
    if not secrets.compare_digest(digest(str(claims.get('nonce', ''))), flow.nonce_hash):
        raise ValueError('Nonce mismatch')
    if claims.get('azp', os.environ['GOOGLE_CLIENT_ID']) != os.environ['GOOGLE_CLIENT_ID']:
        raise ValueError('Authorized party mismatch')
    email = claims.get('email', '')
    subject = claims.get('sub', '')
    if claims.get('email_verified') is not True or not isinstance(email, str) or not 3 <= len(email) <= 254 or '@' not in email or not isinstance(subject, str) or not 1 <= len(subject) <= 255:
        raise ValueError('Invalid identity')
    return {'subject': subject, 'email': email.strip().lower(), 'name': str(claims.get('name') or 'Você')[:80]}


class StartInput(BaseModel):
    intent: str = Field(pattern=r'^(login|register|link)$')
    accept_terms_version: int | None = None
    password: SecretStr | None = None


class PasswordInput(BaseModel):
    password: SecretStr


class AndroidGoogleInput(BaseModel):
    state: str = Field(min_length=20, max_length=256)
    id_token: SecretStr


def create_router(db_session, current_user, login_cookie, passwords, dummy_hash, throttle):
    router = APIRouter()

    def actor(request, db):
        key = digest(request.cookies.get('ritmo_session', ''))
        login = db.get(LoginSession, key)
        if not login or login.expires <= time.time():
            return None, None
        user = db.exec(select(User).where(User.id == login.user_id).with_for_update()).first()
        db.expire(login)
        if not user or db.get(LoginSession, key) is None or login.expires <= time.time():
            return None, None
        return user, key

    def reauthenticate(user, password):
        throttle(('google-link-password', user.id), 5)
        value = password.get_secret_value() if password else ''
        valid = passwords.verify(value, user.password if user.password_login_enabled else dummy_hash)
        if not user.password_login_enabled or not valid:
            raise HTTPException(401, 'Confira sua senha atual do Ritmo para confirmar o vínculo.')

    @router.get('/auth/google/config')
    def config():
        return {'enabled': enabled(), 'registration_allowed': os.getenv('ALLOW_REGISTRATION', 'true').lower() == 'true'}

    @router.get('/account/auth')
    def account(db: Session = Depends(db_session), user: User = Depends(current_user)):
        identity = db.exec(select(GoogleIdentity).where(GoogleIdentity.user_id == user.id)).first()
        return {'google_enabled': enabled(), 'password_login_enabled': user.password_login_enabled,
                'google': {'email': identity.email, 'linked_at': identity.linked_at} if identity else None}

    @router.post('/auth/google/start')
    def start(body: StartInput, request: Request, response: Response, db: Session = Depends(db_session)):
        if not enabled():
            raise HTTPException(409, 'O acesso com Google ainda não foi configurado neste servidor.')
        throttle(('google-start-global',), 120)
        user, session_hash = actor(request, db)
        if body.intent == 'link':
            if not user:
                raise HTTPException(401, 'Entre na sua conta Ritmo antes de vincular o Google.')
            reauthenticate(user, body.password)
            if db.exec(select(GoogleIdentity).where(GoogleIdentity.user_id == user.id)).first():
                raise HTTPException(409, 'Esta conta já tem um Google vinculado.')
        elif user:
            raise HTTPException(409, 'Para trocar de conta, saia primeiro. Para vincular, use Conta e acesso.')
        elif body.intent == 'register':
            if os.getenv('ALLOW_REGISTRATION', 'true').lower() != 'true':
                raise HTTPException(403, 'Novos cadastros estão desativados.')
            if body.accept_terms_version != account_terms.VERSION:
                raise HTTPException(400, 'Leia e aceite os termos antes de criar sua conta com Google.')
        now = time.time()
        for expired in db.exec(select(GoogleAuthFlow).where(GoogleAuthFlow.expires_at < now)).all():
            db.delete(expired)
        state, browser, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
        db.add(GoogleAuthFlow(state_hash=digest(state), browser_hash=digest(browser), intent=body.intent,
            owner_user_id=user.id if user else None, session_hash=session_hash,
            accepted_terms_version=body.accept_terms_version if body.intent == 'register' else None,
            code_verifier=verifier, nonce_hash=digest(nonce), expires_at=now + TTL))
        db.commit()
        response.set_cookie(COOKIE, browser, httponly=True, secure=os.getenv('COOKIE_SECURE', 'false').lower() == 'true', samesite='lax', max_age=TTL, path='/')
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode()
        return {'url': AUTHORIZE + '?' + urlencode({'client_id': os.environ['GOOGLE_CLIENT_ID'], 'redirect_uri': origin() + '/api/auth/google/callback',
            'response_type': 'code', 'scope': 'openid email profile', 'state': state, 'nonce': nonce,
            'code_challenge': challenge, 'code_challenge_method': 'S256', 'prompt': 'select_account'})}

    @router.get('/auth/google/callback')
    def callback(request: Request, db: Session = Depends(db_session)):
        state = request.query_params.get('state', '')
        cookie = request.cookies.get(COOKIE, '')
        flow = db.exec(select(GoogleAuthFlow).where(GoogleAuthFlow.state_hash == digest(state)).with_for_update()).first() if 20 <= len(state) <= 256 else None
        valid = flow and flow.status == 'pending' and flow.expires_at > time.time() and cookie and secrets.compare_digest(flow.browser_hash, digest(cookie))
        result = 'failed'
        if valid and enabled():
            if request.query_params.get('error'):
                result = 'cancelled'
            else:
                code = request.query_params.get('code', '')
                if 1 <= len(code) <= 4096:
                    flow.status = 'exchanging'
                    db.add(flow)
                    db.commit()  # One use before external IO; a replay cannot exchange again.
                    try:
                        identity = verify_code(code, flow)
                        flow.subject, flow.email, flow.name = identity['subject'], identity['email'], identity['name']
                        flow.code_verifier, flow.nonce_hash, flow.status = '', '', 'verified'
                        db.add(flow)
                        db.commit()
                        return RedirectResponse(origin() + '/?google_complete=1', status_code=303)
                    except Exception:
                        # Never log authorization codes, tokens, secret or provider exception text.
                        pass
        if flow and valid:
            db.delete(flow)
            db.commit()
        response = RedirectResponse(origin() + '/?google_error=' + result, status_code=303)
        clear_cookie(response)
        return response

    @router.post('/auth/google/complete')
    def complete(request: Request, response: Response, db: Session = Depends(db_session)):
        user, session_hash = actor(request, db)
        browser = request.cookies.get(COOKIE, '')
        flow = db.exec(select(GoogleAuthFlow).where(GoogleAuthFlow.browser_hash == digest(browser)).with_for_update()).first() if browser else None
        if not flow or flow.status != 'verified' or flow.expires_at <= time.time() or not flow.subject or not flow.email:
            raise HTTPException(400, 'O acesso com Google expirou ou já foi usado. Comece novamente.')
        if not enabled():
            raise HTTPException(409, 'O acesso com Google está indisponível.')
        try:
            identity = db.get(GoogleIdentity, flow.subject)
            action = 'login'
            if flow.intent == 'link':
                if not user or user.id != flow.owner_user_id or session_hash != flow.session_hash:
                    raise HTTPException(409, 'A sessão Ritmo mudou. Entre novamente e refaça o vínculo.')
                if identity and identity.user_id != user.id:
                    raise HTTPException(409, 'Esse Google já está vinculado a outra conta Ritmo.')
                other = db.exec(select(GoogleIdentity).where(GoogleIdentity.user_id == user.id)).first()
                if other and other.subject != flow.subject:
                    raise HTTPException(409, 'Esta conta Ritmo já tem outro Google vinculado.')
                if not identity:
                    db.add(GoogleIdentity(subject=flow.subject, user_id=user.id, email=flow.email))
                action = 'linked'
            else:
                if user:
                    raise HTTPException(409, 'Outra sessão Ritmo foi aberta. Saia e tente novamente para trocar de conta.')
                if identity:
                    target = db.exec(select(User).where(User.id == identity.user_id).with_for_update()).first()
                    db.expire_all()
                    identity = db.get(GoogleIdentity, flow.subject)
                    if not identity or not target or identity.user_id != target.id:
                        raise HTTPException(409, 'O vínculo mudou. Comece o acesso novamente.')
                    user = target
                    identity.email = flow.email
                    db.add(identity)
                else:
                    existing = db.exec(select(User.id).where(User.email == flow.email)).first()
                    if existing:
                        raise HTTPException(409, 'Já existe uma conta com esse e-mail. Entre com sua senha do Ritmo e use Conta e acesso para vincular o Google.')
                    if os.getenv('ALLOW_REGISTRATION', 'true').lower() != 'true':
                        raise HTTPException(403, 'Novos cadastros estão desativados.')
                    if flow.intent != 'register' or flow.accepted_terms_version != account_terms.VERSION:
                        raise HTTPException(409, 'Para criar uma conta com Google, escolha Criar conta e aceite os termos primeiro.')
                    user = User(email=flow.email, name=flow.name or 'Você', password=passwords.hash(secrets.token_urlsafe(64)), password_login_enabled=False)
                    db.add(user)
                    db.flush()
                    db.add(Timer(user_id=user.id))
                    account_terms.accept(db, user, account_terms.VERSION)
                    db.add(GoogleIdentity(subject=flow.subject, user_id=user.id, email=flow.email))
                    action = 'registered'
                login_cookie(db, user, response, auth_provider='google')
            db.delete(flow)
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(409, 'Não foi possível concluir o vínculo. Confira sua conta e comece novamente.') from None
        clear_cookie(response)
        return {'ok': True, 'action': action}

    @router.post('/account/google/unlink')
    def unlink(body: PasswordInput, response: Response, db: Session = Depends(db_session), user: User = Depends(current_user)):
        if not user.password_login_enabled:
            raise HTTPException(409, 'Google é o único acesso desta conta. Não é possível removê-lo sem outro método de acesso.')
        reauthenticate(user, body.password)
        identity = db.exec(select(GoogleIdentity).where(GoogleIdentity.user_id == user.id)).first()
        if identity:
            db.delete(identity)
            for session in db.exec(select(LoginSession).where(LoginSession.user_id == user.id, LoginSession.auth_provider == 'google')).all():
                db.delete(session)
            login_cookie(db, user, response)
            db.commit()
        return {'ok': True}

    return router


def create_android_router(db_session, login_token, throttle):
    """Google Credential Manager sign-in for the native app, bound to a one-use nonce."""
    router = APIRouter()

    def android_client_enabled():
        return enabled() and bool(re.fullmatch(r'[A-Za-z0-9_-]+\.apps\.googleusercontent\.com', os.getenv('GOOGLE_ANDROID_CLIENT_ID', '')))

    @router.get('/auth/android/google/challenge')
    def challenge(db: Session = Depends(db_session)):
        if not android_client_enabled():
            raise HTTPException(409, 'O acesso Google no app Android ainda não foi configurado neste servidor.')
        throttle(('android-google-challenge-global',), 120)
        now = time.time()
        for expired in db.exec(select(GoogleAuthFlow).where(GoogleAuthFlow.expires_at < now)).all():
            db.delete(expired)
        state, nonce = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        db.add(GoogleAuthFlow(state_hash=digest(state), browser_hash='android', intent='android_login',
            code_verifier='', nonce_hash=digest(nonce), expires_at=now + TTL))
        db.commit()
        return {'state': state, 'nonce': nonce, 'server_client_id': os.environ['GOOGLE_CLIENT_ID']}

    @router.post('/auth/android/google/login')
    def login_android_google(body: AndroidGoogleInput, db: Session = Depends(db_session)):
        if not android_client_enabled():
            raise HTTPException(409, 'O acesso Google no app Android ainda não foi configurado neste servidor.')
        throttle(('android-google-login-global',), 300)
        flow = db.exec(select(GoogleAuthFlow).where(GoogleAuthFlow.state_hash == digest(body.state)).with_for_update()).first()
        if not flow or flow.intent != 'android_login' or flow.status != 'pending' or flow.expires_at <= time.time():
            raise HTTPException(400, 'A solicitação do Google expirou. Tente entrar novamente.')
        flow.status = 'exchanging'
        db.add(flow)
        db.commit()  # Consume the nonce before verifying the token; retries must obtain a new challenge.

        try:
            token = body.id_token.get_secret_value()
            if not 1 <= len(token) <= 16384:
                raise ValueError('Invalid token')
            with requests.Session() as session:
                transport = GoogleRequest(session=session)

                def bounded_request(url, method='GET', **kwargs):
                    kwargs['timeout'] = 10
                    return transport(url, method=method, **kwargs)

                claims = id_token.verify_oauth2_token(token, bounded_request, os.environ['GOOGLE_CLIENT_ID'])
            if claims.get('azp') != os.environ['GOOGLE_ANDROID_CLIENT_ID']:
                raise ValueError('Authorized party mismatch')
            if not secrets.compare_digest(digest(str(claims.get('nonce', ''))), flow.nonce_hash):
                raise ValueError('Nonce mismatch')
            subject = claims.get('sub', '')
            email = claims.get('email', '')
            if claims.get('email_verified') is not True or not isinstance(subject, str) or not subject or not isinstance(email, str) or '@' not in email:
                raise ValueError('Invalid identity')
        except Exception:
            db.delete(flow)
            db.commit()
            raise HTTPException(401, 'Não foi possível validar a conta Google. Tente novamente.') from None

        identity = db.get(GoogleIdentity, subject)
        if not identity:
            db.delete(flow)
            db.commit()
            raise HTTPException(409, 'Esta conta Google ainda não está vinculada ao Ritmo. Entre pelo site e vincule sua conta em Conta e acesso.')
        user = db.exec(select(User).where(User.id == identity.user_id).with_for_update()).first()
        if not user:
            db.delete(flow)
            db.commit()
            raise HTTPException(401, 'A conta Ritmo vinculada não está disponível.')
        identity.email = email.strip().lower()
        db.add(identity)
        access_token = login_token(db, user, auth_provider='google')
        db.delete(flow)
        db.commit()
        return {'name': user.name, 'access_token': access_token, 'token_type': 'Bearer', 'expires_in': 7 * 86400}

    return router
