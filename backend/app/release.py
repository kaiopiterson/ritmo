"""Public build identity only; never expose configuration or credentials."""
import os
import re

from fastapi import APIRouter, Response

router = APIRouter()


def revision():
    value = os.getenv('RITMO_REVISION', '')
    return value if re.fullmatch(r'[0-9a-f]{40}', value) else 'unknown'


@router.get('/version')
def version(response: Response):
    response.headers['Cache-Control'] = 'no-store'
    return {'service': 'api', 'revision': revision()}
