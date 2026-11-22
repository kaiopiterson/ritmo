"""Turn coordination with consented audio lifecycle, separate from focus accounting."""
from fastapi import HTTPException
from sqlmodel import select
from .models import Conversation, ConversationTurn, ConversationRecording, User
from .conversation_access import accessible_query, access_state
from .audio_storage import interrupt_recordings

ACTIVE = ('running', 'paused', 'awaiting_switch')


def stop_audio(db, session, reason, *, queue=False):
    captures = db.exec(select(ConversationRecording).where(
        ConversationRecording.conversation_id == session.id,
        ConversationRecording.status == 'recording').with_for_update()).all()
    interrupt_recordings(db, session, reason)
    # Explicit controls already hold both participant locks in order. Read-side
    # expiry never acquires additional user locks or starts a microphone.
    if queue:
        from .conversation_transcripts import queue_automatic
        for capture in captures:
            queue_automatic(db, db.get(User, capture.recorder_user_id), session.id, capture.id)


def current_turn(db, session):
    return db.exec(select(ConversationTurn).where(ConversationTurn.conversation_id == session.id, ConversationTurn.user_id == session.user_id, ConversationTurn.number == session.turn_number)).first()


def spent(session, now):
    if session.status != 'running' or session.turn_started_at is None:
        return 0
    return max(0, min(now, session.turn_ends_at) - session.turn_started_at)


def finish_turn(db, session, now):
    stop_audio(db, session, 'turn_finished')
    session.turn_elapsed += spent(session, now)
    session.remaining = 0
    turn = current_turn(db, session)
    if turn:
        turn.elapsed_seconds = min(turn.planned_seconds, session.turn_elapsed)
        turn.ended_at = now
        db.add(turn)
    session.turn_started_at = session.turn_ends_at = None
    session.status = 'awaiting_switch'
    db.add(session)


def reconcile_conversation(db, session, now):
    if session.status == 'running' and session.turn_ends_at is not None and now >= session.turn_ends_at:
        finish_turn(db, session, session.turn_ends_at)
        session.version += 1
        db.add(session)


def begin_turn(db, session, speaker, now):
    if session.turn_number >= 200:
        raise HTTPException(400, 'Esta sessão já tem 200 turnos. Encerre e inicie outra conversa quando quiser.')
    session.turn_number += 1
    session.speaker = speaker
    session.remaining = (session.minutes_a if speaker == 0 else session.minutes_b) * 60
    session.turn_elapsed = 0
    session.turn_started_at = now
    session.turn_ends_at = now + session.remaining
    session.status = 'running'
    db.add(ConversationTurn(user_id=session.user_id, conversation_id=session.id, number=session.turn_number, speaker=speaker, planned_seconds=int(session.remaining), started_at=now))


def control_conversation(db, session, action, now):
    if action == 'start' and session.status == 'draft':
        session.started_at = now
        begin_turn(db, session, session.first_speaker, now)
    elif action == 'pause' and session.status == 'running':
        stop_audio(db, session, 'turn_paused', queue=True)
        elapsed = spent(session, now)
        session.turn_elapsed += elapsed
        session.remaining = max(0, session.remaining - elapsed)
        session.turn_started_at = session.turn_ends_at = None
        session.status = 'paused'
        turn = current_turn(db, session)
        if turn:
            turn.elapsed_seconds = session.turn_elapsed
            db.add(turn)
    elif action == 'resume' and session.status == 'paused':
        session.turn_started_at = now
        session.turn_ends_at = now + session.remaining
        session.status = 'running'
    elif action == 'finish_turn' and session.status in ('running', 'paused'):
        stop_audio(db, session, 'turn_finished', queue=True)
        finish_turn(db, session, now)
    elif action == 'switch' and session.status == 'awaiting_switch':
        begin_turn(db, session, 1 - session.speaker, now)
    elif action == 'end' and session.status != 'ended':
        stop_audio(db, session, 'conversation_ended', queue=True)
        if session.status in ('running', 'paused'):
            finish_turn(db, session, now)
        session.status = 'ended'
        session.ended_at = now
        session.turn_started_at = session.turn_ends_at = None
    else:
        raise HTTPException(409, 'Este controle não está disponível neste estado. Atualize a conversa.')
    session.version += 1
    db.add(session)


def conversation_state(db, user, now):
    sessions = db.exec(accessible_query(user.id).order_by(Conversation.id).with_for_update(of=Conversation).execution_options(populate_existing=True)).all()
    turns = db.exec(select(ConversationTurn).where(ConversationTurn.conversation_id.in_([item.id for item in sessions])).order_by(ConversationTurn.number)).all()
    result = []
    for session in sessions:
        reconcile_conversation(db, session, now)
        records = [turn for turn in turns if turn.conversation_id == session.id]
        remaining = max(0, session.remaining - spent(session, now))
        access = access_state(db, session, user, now)
        result.append({**session.model_dump(), 'remaining_seconds': remaining,
            'capture_mode': 'audio' if any(row['status'] == 'recording' for row in access['audio']['recordings']) else 'none', 'access': access,
            'turns': [turn.model_dump() for turn in records[-20:]],
            'turns_total': len(records),
            'completed_a_seconds': int(sum(turn.elapsed_seconds for turn in records if turn.speaker == 0 and turn.ended_at is not None)),
            'completed_b_seconds': int(sum(turn.elapsed_seconds for turn in records if turn.speaker == 1 and turn.ended_at is not None)),
        })
    return sorted(result, key=lambda item: (item['status'] in ACTIVE, item['created_at']), reverse=True)
