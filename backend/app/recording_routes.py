import time
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, SecretStr, field_validator
from sqlmodel import select
from sqlalchemy import func, or_

from .audio_storage import AudioStore, MAX_BLOCK_BYTES, LEASE_SECONDS, MAX_CAPTURE_MS, _finish
from .models import ConversationRecording as Recording, ConversationTranscriptReview as Review, ConversationTranscript
from .conversation_transcripts import (request_job, transcript_view, get_job,
                                       edit_segment, delete_transcript)


def recording_summaries(db, item, access, user):
    if not access or not access.active:
        return []
    peer = access.partner_user_id if user.id == item.user_id else item.user_id
    records = db.exec(select(Recording).where(Recording.conversation_id == item.id,
        Recording.access_version == access.version).order_by(Recording.created_at.desc()).limit(50)).all()
    now = time.time()
    return [{'id': row.id, 'status': 'deleted' if row.expires_at <= now else 'interrupted'
        if row.status == 'recording' and (now-row.last_seen_at >= LEASE_SECONDS or now-row.created_at >= MAX_CAPTURE_MS/1000)
        else row.status, 'stop_reason': row.stop_reason, 'created_at': row.created_at,
        'expires_at': row.expires_at, 'next_sequence': row.next_sequence,
        'last_offset_ms': row.last_offset_ms, 'stored_bytes': row.stored_bytes,
        'recorder_self': row.recorder_user_id == user.id,
        'transcript': transcript_view(db, row, user, peer)} for row in records]


def previous_link_count(db, item, access, user):
    if user.id != item.user_id:
        return 0
    return db.exec(select(func.count()).select_from(Recording).outerjoin(ConversationTranscript,
        ConversationTranscript.recording_id == Recording.id).where(Recording.conversation_id == item.id,
        Recording.access_version != access.version if access and access.active else True,
        or_(Recording.status != 'deleted', ConversationTranscript.ciphertext.is_not(None)))).one()


class RecordingStart(BaseModel):
    recording_id: str
    writer_token: SecretStr
    mime_type: Literal['audio/webm;codecs=opus', 'audio/ogg;codecs=opus']


class Heartbeat(BaseModel):
    writer_token: SecretStr
    observed_offset_ms: int = Field(ge=0, le=MAX_CAPTURE_MS)


class RecordingStop(BaseModel):
    writer_token: SecretStr


class SegmentEdit(BaseModel):
    expected_version: int = Field(ge=0)
    index: int = Field(ge=0, le=1500)
    text: str = Field(max_length=4000)
    speaker: Literal[0, 1] | None = None

    @field_validator('speaker', mode='before')
    @classmethod
    def explicit_speaker(cls, value):
        if value is not None and type(value) is not int:
            raise ValueError('Escolha um participante ou não identificado.')
        return value


class TranscriptReview(BaseModel):
    expected_version: int = Field(ge=0)


def create_router(db_session, current_user):
    router = APIRouter()
    prefix = '/conversations/{conversation_id}/recordings'

    def context(db, user, conversation_id, recording_id):
        store = AudioStore(db, user)
        item, access = store._lock(conversation_id)
        recording = store._record(item, access, recording_id)
        return store, item, access, recording

    @router.delete('/conversations/{conversation_id}/audio-previous-links')
    def erase_previous(conversation_id: str, db=Depends(db_session), user=Depends(current_user)):
        store = AudioStore(db, user)
        item, access = store._lock(conversation_id)
        from .conversation_access import owner_only
        owner_only(item, user)
        records = db.exec(select(Recording).where(Recording.conversation_id == item.id,
            Recording.access_version != access.version if access and access.active else True)
            .order_by(Recording.id)).all()
        for recording in records:
            store.delete(conversation_id, recording.id)
        db.commit()
        return {'ok': True}

    @router.post(prefix)
    def start(conversation_id: str, body: RecordingStart, db=Depends(db_session), user=Depends(current_user)):
        result = AudioStore(db, user).start(conversation_id, body.recording_id, body.writer_token.get_secret_value(), body.mime_type)
        db.commit()
        return result

    @router.put(prefix+'/{recording_id}/blocks/{sequence}')
    async def upload(conversation_id: str, recording_id: str, sequence: int, start_ms: int, end_ms: int,
                     request: Request, db=Depends(db_session), user=Depends(current_user)):
        # Authenticate first, bound the body before acquiring participant locks.
        payload = bytearray()
        async for chunk in request.stream():
            if len(payload)+len(chunk) > MAX_BLOCK_BYTES:
                raise HTTPException(413, 'Bloco de áudio muito grande.')
            payload.extend(chunk)
        token = request.headers.get('x-ritmo-recorder', '')
        result = AudioStore(db, user).upload(conversation_id, recording_id, token,
                                             sequence, start_ms, end_ms, bytes(payload))
        from .conversation_transcripts import queue_automatic
        queue_automatic(db, user, conversation_id, recording_id)
        db.commit()
        return result

    @router.post(prefix+'/{recording_id}/heartbeat')
    def heartbeat(conversation_id: str, recording_id: str, body: Heartbeat,
                  db=Depends(db_session), user=Depends(current_user)):
        result = AudioStore(db, user).heartbeat(conversation_id, recording_id,
            body.writer_token.get_secret_value(), body.observed_offset_ms)
        db.commit()
        return result

    @router.post(prefix+'/{recording_id}/stop')
    def stop(conversation_id: str, recording_id: str, body: RecordingStop,
             db=Depends(db_session), user=Depends(current_user)):
        result = AudioStore(db, user).stop(conversation_id, recording_id, body.writer_token.get_secret_value())
        from .conversation_transcripts import queue_automatic
        queue_automatic(db, user, conversation_id, recording_id)
        db.commit()
        return result

    @router.post(prefix+'/{recording_id}/interrupt')
    def interrupt(conversation_id: str, recording_id: str, db=Depends(db_session), user=Depends(current_user)):
        store, item, access, recording = context(db, user, conversation_id, recording_id)
        _finish(db, recording, 'participant_stopped', time.time())
        from .conversation_transcripts import queue_automatic
        queue_automatic(db, user, conversation_id, recording_id)
        result = store.inspect(conversation_id, recording_id)
        db.commit()
        return result

    @router.get(prefix+'/{recording_id}')
    def inspect(conversation_id: str, recording_id: str, db=Depends(db_session), user=Depends(current_user)):
        result = AudioStore(db, user).inspect(conversation_id, recording_id)
        db.commit()
        return result

    @router.get(prefix+'/{recording_id}/media')
    def media(conversation_id: str, recording_id: str, db=Depends(db_session), user=Depends(current_user)):
        store, item, access, recording = context(db, user, conversation_id, recording_id)
        manifest = store.inspect(conversation_id, recording_id)
        if recording.status == 'deleted' or recording.expires_at <= time.time():
            raise HTTPException(410, 'O áudio foi apagado ou expirou.')
        if recording.status == 'recording' or manifest['missing_sequences'] or not manifest['confirmed_sequences']:
            raise HTTPException(409, 'Pare a captura e confira os blocos antes de ouvir.')
        payload = b''.join(store.read_block(conversation_id, recording_id, seq) for seq in manifest['confirmed_sequences'])
        from .local_speech import media_for_playback
        try:
            payload = media_for_playback(payload, recording.mime_type)
        except RuntimeError:
            raise HTTPException(422, 'O áudio está incompleto, inválido ou ocupado. Tente novamente depois.') from None
        db.commit()
        return Response(payload, media_type=recording.mime_type, headers={'Cache-Control': 'no-store'})

    @router.delete(prefix+'/{recording_id}')
    def delete(conversation_id: str, recording_id: str, db=Depends(db_session), user=Depends(current_user)):
        AudioStore(db, user).delete(conversation_id, recording_id)
        db.commit()
        return {'ok': True}

    @router.post(prefix+'/{recording_id}/transcribe')
    def transcribe(conversation_id: str, recording_id: str, db=Depends(db_session), user=Depends(current_user)):
        job = request_job(db, user, conversation_id, recording_id)
        result = {'status': job.status, 'version': job.version}
        db.commit()
        return result

    @router.get(prefix+'/{recording_id}/transcript')
    def transcript(conversation_id: str, recording_id: str, db=Depends(db_session), user=Depends(current_user)):
        store, item, access, recording = context(db, user, conversation_id, recording_id)
        result = transcript_view(db, recording, user,
            access.partner_user_id if user.id == item.user_id else item.user_id, include_text=True)
        db.commit()
        return result

    @router.put(prefix+'/{recording_id}/transcript')
    def edit(conversation_id: str, recording_id: str, body: SegmentEdit,
             db=Depends(db_session), user=Depends(current_user)):
        store, item, access, recording = context(db, user, conversation_id, recording_id)
        edit_segment(db, recording, body.expected_version, body.index, body.text, body.speaker)
        db.commit()
        return {'ok': True}

    @router.post(prefix+'/{recording_id}/transcript/review')
    def review(conversation_id: str, recording_id: str, body: TranscriptReview,
               db=Depends(db_session), user=Depends(current_user)):
        store, item, access, recording = context(db, user, conversation_id, recording_id)
        job = get_job(db, recording)
        if not job or job.status != 'ready' or job.expires_at <= time.time() or job.version != body.expected_version:
            raise HTTPException(409, 'O texto mudou ou expirou. Atualize antes de revisar.')
        old = db.get(Review, (recording_id, user.id))
        from .conversation_transcripts import unseal
        if recording.status == 'recording' or unseal(recording, job.ciphertext).get('partial', False):
            raise HTTPException(409, 'Espere a versão final antes de marcar a revisão.')
        row = old or Review(recording_id=recording_id, user_id=user.id, transcript_version=job.version)
        row.transcript_version, row.reviewed_at = job.version, time.time()
        db.add(row); db.commit()
        return {'ok': True}

    @router.delete(prefix+'/{recording_id}/transcript')
    def delete_text(conversation_id: str, recording_id: str, db=Depends(db_session), user=Depends(current_user)):
        store, item, access, recording = context(db, user, conversation_id, recording_id)
        delete_transcript(db, recording)
        db.commit()
        return {'ok': True}

    return router
