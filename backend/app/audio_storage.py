"""Private encrypted storage for explicitly consented audio capture.

Production requires an enabled local runtime, fresh bilateral consents,
the payload-excluding backup policy and a separate encryption key.
Every operation must run in one caller-owned transaction; never commit in helpers.
"""
import hashlib
import hmac
import json
import os
import re
import time
from uuid import UUID

from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException
from sqlalchemy import func
from sqlmodel import Session, select

from .models import (ConversationRecording as Recording, ConversationAudioBlock as Block,
                     ConversationAudioGap as Gap, AudioStorageQuota as Quota, User)

MAX_BLOCK_BYTES = 256 * 1024
MAX_CAPTURE_BYTES = 4 * 1024 * 1024
MAX_CONVERSATION_BYTES = 8 * 1024 * 1024
MAX_ACCOUNT_BYTES = 16 * 1024 * 1024
MAX_GLOBAL_BYTES = 64 * 1024 * 1024
MAX_CAPTURE_MS = 600_000
MAX_BLOCKS = 600
LEASE_SECONDS = 60
RETENTION_SECONDS = 7 * 86400
MIME_TYPES = {'audio/webm;codecs=opus', 'audio/ogg;codecs=opus'}


def capture_enabled():
    from .local_speech import runtime_ready
    if os.getenv('AUDIO_CAPTURE_ENABLED', '').lower() != 'true' or os.getenv('AUDIO_BACKUP_POLICY') != 'exclude_payloads':
        return False
    try:
        _vault()
        return runtime_ready()
    except HTTPException:
        return False


def _fail(status, detail):
    raise HTTPException(status, detail)


def _vault():
    try:
        return Fernet(os.environ['AUDIO_STORAGE_KEY'].encode())
    except (KeyError, ValueError):
        _fail(503, 'Armazenamento de áudio não configurado.')


def _token_hash(token):
    if not isinstance(token, str) or not re.fullmatch(r'[A-Za-z0-9_-]{43,128}', token):
        _fail(400, 'Identificador do gravador inválido.')
    return hashlib.sha256(token.encode()).hexdigest()


def _quota(db):
    row = db.exec(select(Quota).where(Quota.id == 1).with_for_update().execution_options(populate_existing=True)).first()
    if not row:
        _fail(503, 'Controle de armazenamento indisponível.')
    return row


def _finish(db, recording, reason, now):
    if recording.status != 'recording':
        return
    recording.status = 'stopped' if reason == 'explicit_stop' else 'interrupted'
    recording.stop_reason, recording.ended_at = reason, now
    # A clock/heartbeat only reports possible missing media; it cannot recreate it.
    if reason != 'explicit_stop' or recording.observed_offset_ms > recording.last_offset_ms:
        db.add(Gap(recording_id=recording.id, start_ms=recording.last_offset_ms,
                   end_ms=recording.observed_offset_ms if recording.observed_offset_ms > recording.last_offset_ms else None,
                   reason=reason))
    db.add(recording)


def interrupt_recordings(db, item, reason):
    now = time.time()
    for recording in db.exec(select(Recording).where(
            Recording.conversation_id == item.id, Recording.status == 'recording')
            .with_for_update().execution_options(populate_existing=True)).all():
        _finish(db, recording, reason, now)


def _purge(db, recording, reason):
    from .conversation_transcripts import delete_transcript
    if reason in ('explicit_delete', 'conversation_deleted'):
        delete_transcript(db, recording, remove_row=reason == 'conversation_deleted')
        db.flush()
    quota = _quota(db)
    blocks = db.exec(select(Block).where(Block.recording_id == recording.id)).all()
    actual = sum(block.byte_count for block in blocks if block.ciphertext is not None)
    # The reservation may survive a restore that omitted payload rows. Release
    # that reservation as well; never silently under-account existing blocks.
    removed = recording.stored_bytes
    if actual > removed:
        _fail(503, 'Controle de armazenamento inconsistente.')
    if quota.stored_bytes < removed:
        _fail(503, 'Controle de armazenamento inconsistente.')
    for block in blocks:
        block.ciphertext = None
        db.add(block)
    quota.stored_bytes -= removed
    recording.stored_bytes = 0
    recording.status, recording.stop_reason = 'deleted', reason
    recording.ended_at = recording.ended_at or time.time()
    db.add(quota)
    db.add(recording)


def delete_recordings(db, item):
    recordings = db.exec(select(Recording).where(Recording.conversation_id == item.id)
                         .with_for_update().execution_options(populate_existing=True)).all()
    # Lock the shared quota last, after the caller locks users/conversation.
    for recording in recordings:
        _purge(db, recording, 'conversation_deleted')
        for model in (Block, Gap):
            for row in db.exec(select(model).where(model.recording_id == recording.id)).all():
                db.delete(row)
        db.flush()
        db.delete(recording)


def _context(recording, block):
    return {'recording': recording.id, 'conversation': recording.conversation_id,
            'access_version': recording.access_version, 'policy_version': recording.policy_version,
            'mime_type': recording.mime_type, 'sequence': block.sequence,
            'start_ms': block.start_ms, 'end_ms': block.end_ms, 'digest': block.digest}


class AudioStore:
    def __init__(self, db, user, *, clock=time.time):
        self.db, self.user, self.clock = db, user, clock

    def _lock(self, conversation_id):
        # Local import avoids the access -> consent -> storage dependency cycle.
        from .conversation_access import lock_conversation
        return lock_conversation(self.db, conversation_id, self.user)

    def _consents(self, item, access):
        from .conversation_audio import current_consent, valid, POLICY_VERSION
        if not capture_enabled() or POLICY_VERSION < 2:
            _fail(409, 'A captura de áudio ainda não está habilitada.')
        if not access or not access.active:
            _fail(409, 'São necessárias duas contas vinculadas.')
        for identifier in (item.user_id, access.partner_user_id):
            row = current_consent(self.db, item, identifier)
            if not valid(row, access) or not row.allow_recording:
                _fail(409, 'São necessários aceites atuais das duas contas para gravar.')
        return POLICY_VERSION

    def _record(self, item, access, recording_id, *, writer_token=None):
        row = self.db.exec(select(Recording).where(Recording.id == recording_id,
            Recording.conversation_id == item.id).with_for_update().execution_options(populate_existing=True)).first()
        if not row or not access or not access.active or row.access_version != access.version:
            _fail(404, 'Captura não encontrada.')
        if writer_token is not None and (row.recorder_user_id != self.user.id
                or not hmac.compare_digest(row.writer_hash, _token_hash(writer_token))):
            _fail(404, 'Captura não encontrada.')
        return row

    def _live(self, item, access, recording):
        version = self._consents(item, access)
        if (recording.policy_version != version or recording.status != 'recording'
                or self.clock() >= recording.expires_at
                or self.clock() - recording.created_at >= MAX_CAPTURE_MS / 1000
                or self.clock() - recording.last_seen_at >= LEASE_SECONDS
                or item.status == 'ended'):
            _fail(409, 'A captura foi interrompida ou encerrada. Inicie outra explicitamente.')

    def start(self, conversation_id, recording_id, writer_token, mime_type):
        item, access = self._lock(conversation_id)
        policy_version = self._consents(item, access)
        _vault()  # Missing/invalid key must fail before creating any capture.
        try:
            if str(UUID(recording_id)) != recording_id:
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            _fail(400, 'Identificador da captura inválido.')
        hashed = _token_hash(writer_token)
        if mime_type not in MIME_TYPES:
            _fail(400, 'Formato de áudio não suportado.')
        existing = self.db.get(Recording, recording_id)
        if existing:
            row = self._record(item, access, recording_id, writer_token=writer_token)
            self._live(item, access, row)
            if row.mime_type != mime_type:
                _fail(409, 'Este identificador já foi usado com outro formato.')
            return self._manifest(row)
        if item.status != 'running':
            _fail(409, 'Inicie ou continue o turno antes de capturar áudio.')
        rows = self.db.exec(select(Recording).where(Recording.conversation_id == item.id)
                            .with_for_update().execution_options(populate_existing=True)).all()
        if len(rows) >= 50:
            _fail(409, 'Limite de capturas desta conversa atingido.')
        for row in rows:
            if row.status == 'recording':
                if (self.clock() - row.last_seen_at >= LEASE_SECONDS
                        or row.access_version != access.version or row.policy_version != policy_version
                        or self.clock() >= row.expires_at
                        or self.clock() - row.created_at >= MAX_CAPTURE_MS / 1000):
                    _finish(self.db, row, 'capture_interrupted', self.clock())
                else:
                    _fail(409, 'Já existe um gravador ativo nesta conversa.')
        now = self.clock()
        row = Recording(id=recording_id, conversation_id=item.id, recorder_user_id=self.user.id,
            access_version=access.version, policy_version=policy_version, writer_hash=hashed,
            mime_type=mime_type, created_at=now, last_seen_at=now, expires_at=now + RETENTION_SECONDS)
        self.db.add(row)
        self.db.flush()
        return self._manifest(row)

    def heartbeat(self, conversation_id, recording_id, writer_token, observed_offset_ms):
        item, access = self._lock(conversation_id)
        row = self._record(item, access, recording_id, writer_token=writer_token)
        self._live(item, access, row)
        if type(observed_offset_ms) is not int or not row.observed_offset_ms <= observed_offset_ms <= MAX_CAPTURE_MS:
            _fail(400, 'Posição de captura inválida.')
        row.observed_offset_ms, row.last_seen_at = observed_offset_ms, self.clock()
        self.db.add(row)
        return self._manifest(row)

    def upload(self, conversation_id, recording_id, writer_token, sequence, start_ms, end_ms, payload):
        item, access = self._lock(conversation_id)
        row = self._record(item, access, recording_id, writer_token=writer_token)
        self._live(item, access, row)
        if (type(sequence) is not int or not 0 <= sequence < MAX_BLOCKS
                or type(start_ms) is not int or type(end_ms) is not int
                or not 0 <= start_ms < end_ms <= MAX_CAPTURE_MS
                or not isinstance(payload, bytes) or not 0 < len(payload) <= MAX_BLOCK_BYTES):
            _fail(400, 'Bloco ou intervalo de áudio inválido.')
        digest = hashlib.sha256(payload).hexdigest()
        previous = self.db.get(Block, (row.id, sequence))
        if previous:
            if (previous.digest, previous.start_ms, previous.end_ms) != (digest, start_ms, end_ms):
                _fail(409, 'O mesmo bloco foi reenviado com conteúdo ou intervalo diferente.')
            return {'sequence': sequence, 'duplicate': True, 'next_sequence': row.next_sequence}
        if sequence != row.next_sequence or start_ms < row.last_offset_ms:
            _fail(409, 'Envie os blocos em sequência e sem sobreposição.')
        block = Block(recording_id=row.id, sequence=sequence, start_ms=start_ms, end_ms=end_ms,
                      digest=digest, byte_count=0, created_at=self.clock())
        context = json.dumps(_context(row, block), sort_keys=True).encode()
        encrypted = _vault().encrypt(context + b'\n' + payload)
        size = len(encrypted)
        quota = _quota(self.db)
        account_bytes = self.db.exec(select(func.coalesce(func.sum(Recording.stored_bytes), 0))
            .where(Recording.recorder_user_id == self.user.id)).one()
        conversation_bytes = self.db.exec(select(func.coalesce(func.sum(Recording.stored_bytes), 0))
            .where(Recording.conversation_id == item.id)).one()
        if (row.stored_bytes + size > MAX_CAPTURE_BYTES or conversation_bytes + size > MAX_CONVERSATION_BYTES
                or account_bytes + size > MAX_ACCOUNT_BYTES or quota.stored_bytes + size > MAX_GLOBAL_BYTES):
            _fail(413, 'Limite de armazenamento de áudio atingido. Nenhum bloco foi confirmado.')
        if start_ms > row.last_offset_ms:
            self.db.add(Gap(recording_id=row.id, start_ms=row.last_offset_ms,
                            end_ms=start_ms, reason='unconfirmed_interval'))
        block.ciphertext, block.byte_count = encrypted, size
        row.next_sequence += 1
        row.last_offset_ms = end_ms
        row.observed_offset_ms = max(row.observed_offset_ms, end_ms)
        row.stored_bytes += size
        row.last_seen_at = self.clock()
        quota.stored_bytes += size
        self.db.add_all([block, row, quota])
        self.db.flush()
        return {'sequence': sequence, 'duplicate': False, 'next_sequence': row.next_sequence}

    def stop(self, conversation_id, recording_id, writer_token):
        item, access = self._lock(conversation_id)
        row = self._record(item, access, recording_id, writer_token=writer_token)
        reason = 'capture_interrupted' if self.clock() - row.last_seen_at >= LEASE_SECONDS else 'explicit_stop'
        _finish(self.db, row, reason, self.clock())
        return self._manifest(row)

    def inspect(self, conversation_id, recording_id):
        item, access = self._lock(conversation_id)
        row = self._record(item, access, recording_id)
        if row.status == 'recording' and (self.clock() - row.last_seen_at >= LEASE_SECONDS
                or self.clock() - row.created_at >= MAX_CAPTURE_MS / 1000):
            _finish(self.db, row, 'capture_interrupted', self.clock())
        if self.clock() >= row.expires_at and row.status != 'deleted':
            _purge(self.db, row, 'retention_expired')
        return self._manifest(row)

    def read_block(self, conversation_id, recording_id, sequence):
        item, access = self._lock(conversation_id)
        row = self._record(item, access, recording_id)
        if self.clock() >= row.expires_at or row.status == 'deleted':
            _fail(410, 'O áudio foi apagado ou expirou.')
        block = self.db.get(Block, (row.id, sequence))
        if not block or block.ciphertext is None:
            _fail(404, 'Bloco não encontrado.')
        try:
            encoded_context, payload = _vault().decrypt(block.ciphertext).split(b'\n', 1)
            if (json.loads(encoded_context) != _context(row, block)
                    or hashlib.sha256(payload).hexdigest() != block.digest):
                raise InvalidToken()
            return payload
        except (InvalidToken, ValueError, TypeError):
            _fail(503, 'Não foi possível recuperar este bloco de áudio.')

    def delete(self, conversation_id, recording_id):
        item, access = self._lock(conversation_id)
        # Original owner can erase old-link data without revealing it to a new peer.
        row = self.db.get(Recording, recording_id)
        if not row or row.conversation_id != item.id:
            _fail(404, 'Captura não encontrada.')
        if self.user.id != item.user_id:
            row = self._record(item, access, recording_id)
        _purge(self.db, row, 'explicit_delete')

    def _manifest(self, recording):
        self.db.flush()
        confirmed = self.db.exec(select(Block.sequence).where(Block.recording_id == recording.id,
                                                              Block.ciphertext.is_not(None))).all()
        return {'id': recording.id, 'mime_type': recording.mime_type, 'status': recording.status, 'stop_reason': recording.stop_reason,
            'next_sequence': recording.next_sequence, 'last_offset_ms': recording.last_offset_ms,
            'observed_offset_ms': recording.observed_offset_ms, 'stored_bytes': recording.stored_bytes,
            'expires_at': recording.expires_at,
            'confirmed_sequences': sorted(confirmed),
            'missing_sequences': sorted(set(range(recording.next_sequence)) - set(confirmed)) if recording.status != 'deleted' else [],
            'gaps': [{'start_ms': gap.start_ms, 'end_ms': gap.end_ms, 'reason': gap.reason}
                     for gap in self.db.exec(select(Gap).where(Gap.recording_id == recording.id)
                        .order_by(Gap.start_ms, Gap.id)).all()]}


def expire_recordings(engine, *, now=None, limit=100):
    """Bounded maintenance batch; caller must schedule it before capture activation.

    One transaction per recording avoids acquiring unrelated users out of order.
    Reads deny expired audio even before physical ciphertext cleanup completes.
    """
    now = time.time() if now is None else now
    with Session(engine) as db:
        identifiers = [(row.id, row.conversation_id) for row in db.exec(select(Recording).where(
            Recording.expires_at <= now, Recording.status != 'deleted')
            .order_by(Recording.expires_at, Recording.id).limit(limit)).all()]
    deleted = 0
    for identifier, conversation_id in identifiers:
        with Session(engine) as db:
            from .models import Conversation
            item = db.get(Conversation, conversation_id)
            if not item:
                continue
            owner = db.get(User, item.user_id)
            if not owner:
                continue
            AudioStore(db, owner)._lock(conversation_id)
            row = db.exec(select(Recording).where(Recording.id == identifier)
                          .with_for_update().execution_options(populate_existing=True)).first()
            if row and row.expires_at <= now and row.status != 'deleted':
                _purge(db, row, 'retention_expired')
                db.commit()
                deleted += 1
    return deleted
