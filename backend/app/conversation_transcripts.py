"""Encrypted local jobs and review. Original text is preserved beside corrections."""
import json
import threading
import time

from fastapi import HTTPException
from sqlalchemy import func, text
from sqlmodel import Session, select

from .audio_storage import AudioStore, _vault, _quota
from .models import (ConversationRecording as Recording, ConversationTranscript as Transcript,
    ConversationTranscriptReview as Review, ConversationAudioBlock as Block, User)

RETENTION = 30 * 86400
WORKER_LOCK = threading.Lock()


def require_transcription(db, item, access):
    from .conversation_audio import current_consent, valid, POLICY_VERSION
    from .audio_storage import capture_enabled
    if not capture_enabled() or not access or not access.active:
        raise HTTPException(409, 'A transcrição local não está disponível para este vínculo.')
    for identifier in (item.user_id, access.partner_user_id):
        row = current_consent(db, item, identifier)
        if not valid(row, access) or not row.allow_recording or not row.allow_transcription:
            raise HTTPException(409, 'As duas pessoas precisam aceitar a transcrição local.')
    return POLICY_VERSION


def get_job(db, recording):
    return db.exec(select(Transcript).where(Transcript.recording_id == recording.id)
                   .with_for_update().execution_options(populate_existing=True)).first()


def seal(recording, value):
    prefix = f'ritmo-transcript-v1:{recording.id}:{recording.access_version}:{recording.policy_version}\n'.encode()
    result = _vault().encrypt(prefix + json.dumps(value, ensure_ascii=False).encode())
    if len(result) > 512 * 1024:
        raise HTTPException(413, 'A transcrição excede o limite de tamanho.')
    return result


def unseal(recording, ciphertext):
    from cryptography.fernet import InvalidToken
    try:
        decoded = _vault().decrypt(ciphertext)
        prefix, data = decoded.split(b'\n', 1)
        expected = f'ritmo-transcript-v1:{recording.id}:{recording.access_version}:{recording.policy_version}'
        if prefix.decode() != expected:
            raise InvalidToken()
        return json.loads(data)
    except (InvalidToken, ValueError, TypeError, UnicodeError):
        raise HTTPException(503, 'Não foi possível abrir a transcrição.') from None


def reserve_text(db, recording, encrypted, job):
    _quota(db)  # Serialize global text capacity across unrelated pairs.
    total = db.exec(select(func.coalesce(func.sum(func.length(Transcript.ciphertext)), 0))).one()
    account = db.exec(select(func.coalesce(func.sum(func.length(Transcript.ciphertext)), 0))
        .join(Recording, Recording.id == Transcript.recording_id)
        .where(Recording.recorder_user_id == recording.recorder_user_id)).one()
    previous = len(job.ciphertext) if job.ciphertext else 0
    if total - previous + len(encrypted) > 16 * 1024 * 1024 or account - previous + len(encrypted) > 4 * 1024 * 1024:
        raise HTTPException(413, 'Limite de armazenamento de transcrições atingido.')


def request_job(db, user, conversation_id, recording_id):
    store = AudioStore(db, user)
    item, access = store._lock(conversation_id)
    recording = store._record(item, access, recording_id)
    version = require_transcription(db, item, access)
    if recording.policy_version != version or recording.status not in ('recording', 'stopped', 'interrupted') or recording.expires_at <= time.time():
        raise HTTPException(409, 'O áudio precisa estar disponível para transcrever.')
    manifest = store.inspect(conversation_id, recording_id)
    if not manifest['confirmed_sequences'] or manifest['missing_sequences']:
        raise HTTPException(409, 'Não há áudio confirmado completo nesta captura.')
    job = get_job(db, recording)
    if job and job.status in ('queued', 'processing'):
        return job
    if job and job.status == 'ready':
        previous = unseal(recording, job.ciphertext)
        # Final transcripts and their manual corrections are immutable to inference.
        if not previous.get('partial', False):
            return job
        if recording.status == 'recording' and (previous.get('source_sequence', 0) >= recording.next_sequence
                or time.time()-job.requested_at < 25):
            return job
    if job and job.status in ('failed', 'blocked') and recording.status == 'recording' and time.time()-job.requested_at < 30:
        return job
    _quota(db)
    queued = db.exec(select(func.count()).select_from(Transcript).where(Transcript.status.in_(['queued', 'processing']))).one()
    if queued >= 10:
        raise HTTPException(429, 'A fila local está cheia. Tente novamente depois.')
    job = job or Transcript(recording_id=recording.id, access_version=access.version,
        policy_version=version, expires_at=time.time()+RETENTION)
    if job.status == 'deleted' or job.expires_at <= time.time():
        raise HTTPException(410, 'A transcrição foi apagada ou expirou.')
    job.status, job.error_code, job.processing_at = 'queued', None, None
    job.requested_at = time.time()
    job.version += 1
    db.add(job)
    return job


def queue_automatic(db, user, conversation_id, recording_id):
    """Best effort; audio remains saved if ASR lacks permission/capacity."""
    try:
        with db.begin_nested():
            recording = db.get(Recording, recording_id)
            job = get_job(db, recording)
            if job and job.status in ('failed', 'blocked', 'deleted'):
                return
            request_job(db, user, conversation_id, recording_id)
    except HTTPException:
        pass


def transcript_view(db, recording, user, peer_id=None, include_text=False):
    job = get_job(db, recording)
    if not job:
        return {'status': 'none', 'version': 0}
    expired = job.expires_at <= time.time()
    reviews = db.exec(select(Review).where(Review.recording_id == recording.id,
                                          Review.transcript_version == job.version)).all()
    value = {'status': 'deleted' if expired else job.status, 'version': job.version,
        'expires_at': job.expires_at, 'error_code': job.error_code,
        'reviewed_self': any(row.user_id == user.id for row in reviews),
        'reviewed_other': any(row.user_id == peer_id for row in reviews)}
    if include_text and not expired and job.status in ('ready', 'queued', 'processing', 'failed') and job.ciphertext:
        value['content'] = unseal(recording, job.ciphertext)
    return value


def delete_transcript(db, recording, remove_row=False):
    job = get_job(db, recording)
    for row in db.exec(select(Review).where(Review.recording_id == recording.id)).all():
        db.delete(row)
    if job:
        if remove_row:
            db.delete(job)
        else:
            job.ciphertext, job.status, job.error_code = None, 'deleted', None
            job.version += 1
            db.add(job)


def interrupt_jobs(db, item):
    identifiers = select(Recording.id).where(Recording.conversation_id == item.id)
    for job in db.exec(select(Transcript).where(Transcript.recording_id.in_(identifiers),
            Transcript.status.in_(['queued', 'processing']))).all():
        job.status, job.error_code = 'blocked', 'authorization_changed'
        job.version += 1
        db.add(job)


def edit_segment(db, recording, expected_version, index, content, speaker):
    job = get_job(db, recording)
    if not job or job.status != 'ready' or job.expires_at <= time.time():
        raise HTTPException(409, 'A transcrição não está disponível para edição.')
    if job.version != expected_version:
        raise HTTPException(409, 'O texto mudou em outro aparelho. Atualize e revise.')
    value = unseal(recording, job.ciphertext)
    if recording.status == 'recording' or value.get('partial', False):
        raise HTTPException(409, 'Espere o fim da captura e a versão final para corrigir.')
    segment = next((row for row in value['segments'] if row['index'] == index), None)
    if segment is None:
        raise HTTPException(404, 'Trecho não encontrado.')
    segment['text'], segment['speaker'] = content.strip(), speaker
    encrypted = seal(recording, value)
    reserve_text(db, recording, encrypted, job)
    job.ciphertext, job.version = encrypted, job.version + 1
    db.add(job)


def _run_next(engine):
    from .local_speech import transcribe_media
    with Session(engine) as db:
        # Candidate read only. User -> conversation -> recording -> job is the lock order.
        selected = db.exec(select(Transcript.recording_id, Transcript.version).where(Transcript.status == 'queued')
                            .order_by(Transcript.requested_at).limit(1)).first()
        if not selected:
            return False
        candidate, candidate_version = selected
        recording = db.get(Recording, candidate)
        if not recording:
            return False
        conversation_id, recorder_id = recording.conversation_id, recording.recorder_user_id
        user = db.get(User, recorder_id)
        store = AudioStore(db, user)
        try:
            item, access = store._lock(conversation_id)
            recording = store._record(item, access, candidate)
            policy_version = require_transcription(db, item, access)
            job = get_job(db, recording)
            if not job or job.status != 'queued':
                return False
            if recording.policy_version != policy_version or job.policy_version != policy_version:
                raise HTTPException(409, 'policy_changed')
            if job.expires_at <= time.time():
                delete_transcript(db, recording)
                db.commit()
                return True
            manifest = store.inspect(conversation_id, candidate)
            if recording.status not in ('recording', 'stopped', 'interrupted') or not manifest['confirmed_sequences'] or manifest['missing_sequences']:
                raise HTTPException(409, 'audio_unavailable')
            snapshot_sequence = recording.next_sequence
            partial = recording.status == 'recording'
            media = b''.join(store.read_block(conversation_id, candidate, seq) for seq in manifest['confirmed_sequences'])
            mime_type = recording.mime_type
            attempt = job.version
            job.status, job.processing_at = 'processing', time.time()
            db.add(job); db.commit()
        except HTTPException:
            db.rollback()
            _mark_failed(engine, conversation_id, candidate, candidate_version, 'queued', 'audio_or_permission_unavailable')
            return False
    result, error = None, None
    try:
        result = transcribe_media(media, mime_type)
        result['partial'], result['source_sequence'] = partial, snapshot_sequence
        if manifest['gaps']:
            result['warnings'].append('Há intervalos não confirmados. Os tempos se referem ao áudio recuperado.')
    except Exception:
        error = 'local_transcription_failed'
    finally:
        media = b''
    with Session(engine) as db:
        user = db.get(User, recorder_id)
        try:
            store = AudioStore(db, user)
            item, access = store._lock(conversation_id)
            recording = store._record(item, access, candidate)
            job = get_job(db, recording)
            if not job or job.status != 'processing' or job.version != attempt:
                return True
            try:
                policy_version = require_transcription(db, item, access)
                if (recording.policy_version != policy_version or job.policy_version != policy_version
                        or recording.status == 'deleted' or recording.expires_at <= time.time() or job.expires_at <= time.time()):
                    raise HTTPException(409)
            except HTTPException:
                job.status, job.error_code = 'blocked', 'authorization_changed'
            else:
                if error:
                    job.status, job.error_code = 'failed', error
                else:
                    # A stopped capture with no additional blocks already has its
                    # complete snapshot. Otherwise queue one final reconciliation.
                    result['partial'] = recording.status == 'recording' or snapshot_sequence != recording.next_sequence
                    encrypted = seal(recording, result)
                    reserve_text(db, recording, encrypted, job)
                    job.ciphertext, job.status, job.error_code = encrypted, 'ready', None
                    if recording.status != 'recording' and result['partial']:
                        job.status = 'queued'
                        job.requested_at = time.time()
            job.version += 1
            db.add(job); db.commit()
        except HTTPException:
            db.rollback()
            _mark_failed(engine, conversation_id, candidate, attempt, 'processing', 'result_unavailable')
    return True


def _mark_failed(engine, conversation_id, recording_id, version, status, code):
    from .models import Conversation
    with Session(engine) as db:
        item = db.get(Conversation, conversation_id)
        if not item:
            return
        owner = db.get(User, item.user_id)
        AudioStore(db, owner)._lock(conversation_id)
        recording = db.get(Recording, recording_id)
        if not recording:
            return
        job = get_job(db, recording)
        if job and job.status == status and job.version == version:
            job.status, job.error_code, job.version = 'failed', code, job.version+1
            db.add(job); db.commit()


def process_next_job(engine):
    if not WORKER_LOCK.acquire(blocking=False):
        return False
    try:
        with engine.connect() as connection:
            postgres = engine.dialect.name == 'postgresql'
            if postgres and not connection.execute(text('SELECT pg_try_advisory_lock(734821908)')).scalar():
                return False
            try:
                return _run_next(engine)
            finally:
                if postgres:
                    connection.execute(text('SELECT pg_advisory_unlock(734821908)'))
    finally:
        WORKER_LOCK.release()


def maintain_transcripts(engine):
    now = time.time()
    with Session(engine) as db:
        ids = db.exec(select(Transcript.recording_id).where(
            ((Transcript.expires_at <= now) & (Transcript.status != 'deleted')) |
            ((Transcript.status == 'processing') & (Transcript.processing_at < now-300)))
            .limit(100)).all()
    for identifier in ids:
        with Session(engine) as db:
            recording = db.get(Recording, identifier)
            if not recording:
                continue
            user = db.get(User, recording.recorder_user_id)
            try:
                # Lock current participants even when the old recorder was unlinked.
                from .models import Conversation
                item = db.get(Conversation, recording.conversation_id)
                owner = db.get(User, item.user_id)
                AudioStore(db, owner)._lock(item.id)
                job = get_job(db, recording)
                if job and job.expires_at <= now:
                    delete_transcript(db, recording)
                elif job and job.status == 'processing' and job.processing_at < now-300:
                    job.status, job.error_code, job.version = 'failed', 'processing_interrupted', job.version+1
                    db.add(job)
                db.commit()
            except HTTPException:
                db.rollback()
