"""Separate, versioned consents for explicit capture and local transcription."""
import time

from fastapi import HTTPException
from sqlmodel import select

from .models import ConversationAudioConsent, ConversationAudioEvent
from .audio_storage import interrupt_recordings, delete_recordings, capture_enabled

POLICY_VERSION = 2
POLICY = {
    'version': POLICY_VERSION,
    'processing': 'local_only',
    'audio_retention_days': 7,
    'transcript_retention_days': 30,
    'ai_summary_authorized': False,
    'external_sharing_authorized': False,
    'terms': [
        'Aceitar esta política não liga o microfone. A gravação começa somente pelo botão próprio, após aceite das duas contas.',
        'Gravação e transcrição local são escolhas separadas. Os turnos podem ser usados sem áudio.',
        'Áudio e transcrição ficarão acessíveis apenas às duas contas vinculadas. Qualquer uma poderá pedir a exclusão para ambas.',
        'Processamento local, sem enviar áudio ou texto ao Groq, OpenAI ou outro provedor externo.',
        'Áudio por até 7 dias e transcrição por até 30 dias no banco ativo. A expiração é verificada pelo servidor e a limpeza ocorre periodicamente.',
        'Retirar consentimento impede novas capturas e processamento. Retirada não significa apagar registros anteriores.',
        'Os backups feitos pelo script do Ritmo excluem gravações e transcrições. Restaurar um backup não recupera esses conteúdos. Cópias manuais do banco ou volume podem conter dados anteriores.',
        'Resumo por IA, exportação e compartilhamento externo não estão autorizados por estes aceites.',
        'O navegador pode interromper o microfone ao fechar, bloquear a tela ou ir para segundo plano. Só os blocos confirmados são recuperáveis; trechos ausentes são indicados.',
        'Uma mudança de participantes, política ou finalidade exige novos aceites. Atribuição de falantes é manual e revisável.',
    ],
}


def current_consent(db, item, user_id):
    return db.exec(select(ConversationAudioConsent).where(
        ConversationAudioConsent.conversation_id == item.id,
        ConversationAudioConsent.user_id == user_id,
    ).execution_options(populate_existing=True)).first()


def valid(row, access):
    return bool(row and access and access.active and row.access_version == access.version
                and row.policy_version == POLICY_VERSION)


def authorize_with_link(db, item, access, user, *, pending=False):
    from .account_terms import require
    require(db, user)
    row = current_consent(db, item, user.id) or ConversationAudioConsent(conversation_id=item.id, user_id=user.id)
    row.access_version = access.version + (1 if pending else 0)
    row.policy_version = POLICY_VERSION
    row.allow_recording = row.allow_transcription = True
    row.version += 1
    row.updated_at = time.time()
    db.add(row)
    db.add(ConversationAudioEvent(conversation_id=item.id, user_id=user.id, access_version=row.access_version,
        policy_version=POLICY_VERSION, action='saved', allow_recording=True, allow_transcription=True))


def audio_state(db, item, access, user):
    own = current_consent(db, item, user.id)
    peer_id = (access.partner_user_id if item.user_id == user.id else item.user_id) if access and access.active else None
    peer = current_consent(db, item, peer_id) if peer_id else None

    def view(row):
        accepted = valid(row, access)
        return {'recording': bool(accepted and row.allow_recording),
                'transcription': bool(accepted and row.allow_transcription),
                'updated_at': row.updated_at if accepted else None}

    from .recording_routes import recording_summaries, previous_link_count
    available = capture_enabled()
    own_view, peer_view = view(own), view(peer)
    return {'policy': POLICY, 'version': own.version if own else 0,
        'self': view(own), 'other': view(peer),
        # Deliberately fail closed, independent of environment or both acceptances.
        'capture_available': available,
        'audio_authorized': available and own_view['recording'] and peer_view['recording'],
        'transcription_authorized': available and own_view['transcription'] and peer_view['transcription'],
        'requires_policy_review_before_activation': not available,
        'recordings': recording_summaries(db, item, access, user),
        'previous_link_count': previous_link_count(db, item, access, user),
        'events': [{'action': event.action, 'actor': 'self' if event.user_id == user.id else 'other',
                    'recording': event.allow_recording, 'transcription': event.allow_transcription,
                    'created_at': event.created_at}
                   for event in db.exec(select(ConversationAudioEvent).where(
                       ConversationAudioEvent.conversation_id == item.id,
                       ConversationAudioEvent.access_version == (access.version if access else -1),
                       ConversationAudioEvent.policy_version == POLICY_VERSION,
                   ).order_by(ConversationAudioEvent.created_at.desc(), ConversationAudioEvent.id.desc()).limit(20)).all()]}


def save_consent(db, item, access, user, body):
    if not access or not access.active:
        raise HTTPException(409, 'Vincule e confira as duas contas antes de preparar consentimentos de áudio.')
    from .account_terms import require
    require(db, user)
    if body.expected_access_version != access.version or body.policy_version != POLICY_VERSION:
        raise HTTPException(409, 'O vínculo ou a política mudou. Atualize e leia novamente.')
    own = current_consent(db, item, user.id)
    if body.expected_consent_version != (own.version if own else 0):
        raise HTTPException(409, 'Sua escolha mudou em outro aparelho. Atualize antes de salvar.')
    if not body.confirm_policy or not body.allow_recording:
        raise HTTPException(400, 'Leia a política e aceite a gravação. Para retirar, use Retirar meus consentimentos.')
    if (valid(own, access) and own.allow_recording == body.allow_recording
            and own.allow_transcription == body.allow_transcription):
        return
    own = own or ConversationAudioConsent(conversation_id=item.id, user_id=user.id,
                                         access_version=access.version, policy_version=POLICY_VERSION)
    own.access_version, own.policy_version = access.version, POLICY_VERSION
    own.allow_recording, own.allow_transcription = body.allow_recording, body.allow_transcription
    if not own.allow_transcription:
        from .conversation_transcripts import interrupt_jobs
        interrupt_jobs(db, item)
    own.version += 1
    own.updated_at = time.time()
    db.add(own)
    db.add(ConversationAudioEvent(conversation_id=item.id, user_id=user.id, access_version=access.version,
        policy_version=POLICY_VERSION, action='saved', allow_recording=own.allow_recording,
        allow_transcription=own.allow_transcription))


def withdraw_consent(db, item, access, user):
    from .conversation_transcripts import interrupt_jobs
    interrupt_jobs(db, item)
    own = current_consent(db, item, user.id)
    interrupt_recordings(db, item, 'consent_withdrawn')
    # No stale turn/consent version may block withdrawing; still requires current access.
    if not own or not (own.allow_recording or own.allow_transcription):
        return
    own.allow_recording = own.allow_transcription = False
    own.version += 1
    own.updated_at = time.time()
    db.add(own)
    db.add(ConversationAudioEvent(conversation_id=item.id, user_id=user.id,
        access_version=access.version if access else 0, policy_version=POLICY_VERSION, action='withdrawn'))


def invalidate_consents(db, item):
    from .conversation_transcripts import interrupt_jobs
    interrupt_jobs(db, item)
    interrupt_recordings(db, item, 'access_revoked')
    # Keep monotonic versions as tombstones to reject forms from previous links.
    for row in db.exec(select(ConversationAudioConsent).where(ConversationAudioConsent.conversation_id == item.id)).all():
        row.allow_recording = row.allow_transcription = False
        row.version += 1
        row.updated_at = time.time()
        db.add(row)


def delete_audio_metadata(db, item):
    delete_recordings(db, item)
    for model in (ConversationAudioConsent, ConversationAudioEvent):
        for row in db.exec(select(model).where(model.conversation_id == item.id)).all():
            db.delete(row)
