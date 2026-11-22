"""Versioned account terms; never a substitute for conversation permission."""
import time
from fastapi import HTTPException
from .models import AccountTerms

VERSION = 1
TERMS = [
    'O Ritmo organiza tarefas, foco e conversas; não substitui atendimento profissional.',
    'No módulo de conversa, áudio e transcrição exigem autorização de cada participante para aquela conversa. Aceitar estes termos não liga o microfone.',
    'Após autorização dos dois, o botão Iniciar com áudio e transcrição inicia o turno e solicita o microfone no aparelho de quem clicou. O texto aparece em atualizações durante a captura e pode conter erros.',
    'Áudio e transcrição são processados localmente e acessíveis às duas contas vinculadas. Não são enviados à IA externa nem compartilhados automaticamente.',
    'Áudio por até sete dias e texto por até trinta dias, cifrados no banco. Qualquer participante pode retirar autorização e apagar os conteúdos para ambos. A criptografia não é de ponta a ponta.',
    'Backups do script do Ritmo excluem áudio e transcrições. Cópias manuais do servidor podem conter dados anteriores. Fechar, recarregar ou suspender o aplicativo pode interromper o microfone e perder áudio ainda não confirmado.',
    'O assistente de organização só envia contexto ao provedor externo com sua autorização. Conversas a dois permanecem separadas desse contexto.',
]


def state(db, user):
    row = db.get(AccountTerms, user.id)
    return {'version': VERSION, 'accepted': bool(row and row.version == VERSION), 'terms': TERMS}


def accept(db, user, version):
    if version != VERSION:
        raise HTTPException(400, 'Leia e aceite a versão atual dos termos de uso.')
    row = db.get(AccountTerms, user.id) or AccountTerms(user_id=user.id)
    row.version, row.accepted_at = VERSION, time.time()
    db.add(row)


def require(db, user):
    if not state(db, user)['accepted']:
        raise HTTPException(409, 'Aceite os termos de uso da conta antes de autorizar áudio.')
