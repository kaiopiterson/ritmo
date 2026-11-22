import json
import os
from cryptography.fernet import Fernet, InvalidToken


def vault():
    key = os.getenv('AI_ENCRYPTION_KEY')
    if not key:
        raise ValueError('Proteção de credenciais não configurada no servidor')
    return Fernet(key.encode())


def encrypt_key(user_id, api_key):
    return vault().encrypt(json.dumps({'user_id': user_id, 'api_key': api_key}).encode()).decode()


def decrypt_key(user_id, encrypted):
    payload = json.loads(vault().decrypt(encrypted.encode()))
    if payload.get('user_id') != user_id:
        raise InvalidToken('Conta incompatível')
    return payload['api_key']
