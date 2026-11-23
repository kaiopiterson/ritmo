import json
import time
from datetime import datetime, timedelta, timezone

import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from google.auth import crypt, exceptions, jwt

from app import google_auth
from app.models import GoogleAuthFlow

CLIENT = 'test.apps.googleusercontent.com'


@pytest.fixture(scope='module')
def signing():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Synthetic Google test key')])
    now = datetime.now(timezone.utc)
    certificate = x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(1).not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1)).sign(key, hashes.SHA256())
    private = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    return crypt.RSASigner.from_string(private, key_id='test-key'), certificate.public_bytes(serialization.Encoding.PEM).decode()


@pytest.mark.parametrize('change,valid', [
    ({}, True), ({'aud': 'other-client'}, False), ({'iss': 'https://attacker.invalid'}, False),
    ({'exp': 1}, False), ({'nonce': 'another-browser'}, False), ({'email_verified': False}, False),
    ({'azp': 'other-client'}, False), ({'sub': ''}, False),
])
def test_real_signature_claims_and_nonce_validation_without_network(monkeypatch, signing, change, valid):
    signer, certificate = signing
    monkeypatch.setenv('GOOGLE_CLIENT_ID', CLIENT)
    monkeypatch.setenv('GOOGLE_CLIENT_SECRET', 'test-only-secret')
    monkeypatch.setenv('APP_ORIGIN', 'http://localhost:3210')
    now = int(time.time())
    claims = {'iss': 'https://accounts.google.com', 'aud': CLIENT, 'sub': '12345', 'email': 'ana@gmail.com', 'email_verified': True,
              'iat': now, 'exp': now + 300, 'nonce': 'browser-nonce', **change}
    encoded = jwt.encode(signer, claims).decode()

    class Client:
        def __init__(self, **kwargs):
            assert kwargs == {'timeout': 10, 'follow_redirects': False}

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def post(self, url, data):
            assert url == google_auth.TOKEN
            assert data['code_verifier'] == 'pkce-verifier'
            assert data['redirect_uri'] == 'http://localhost:3210/api/auth/google/callback'
            return self

        def raise_for_status(self):
            pass

        def json(self):
            return {'id_token': encoded}

    class Certificates:
        status = 200
        data = json.dumps({'test-key': certificate}).encode()

    def transport(url, method='GET', **kwargs):
        assert url == 'https://www.googleapis.com/oauth2/v1/certs'
        assert kwargs['timeout'] == 10
        return Certificates()

    monkeypatch.setattr(google_auth.httpx, 'Client', Client)
    monkeypatch.setattr(google_auth, 'GoogleRequest', lambda session: transport)
    flow = GoogleAuthFlow(state_hash='state', browser_hash='browser', intent='login', code_verifier='pkce-verifier', nonce_hash=google_auth.digest('browser-nonce'), expires_at=now + 300)
    if valid:
        assert google_auth.verify_code('test-code', flow)['subject'] == '12345'
    else:
        with pytest.raises((ValueError, exceptions.GoogleAuthError)):
            google_auth.verify_code('test-code', flow)
