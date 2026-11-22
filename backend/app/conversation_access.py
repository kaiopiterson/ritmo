"""Two-account authorization for turn metadata only; never audio consent."""
import hashlib
import re
import time
from fastapi import HTTPException
from sqlalchemy import and_, or_
from sqlmodel import select
from .models import Conversation, ConversationAccess, ConversationAccessEvent, User
from .conversation_audio import audio_state


def accessible_query(user_id):
    return select(Conversation).outerjoin(ConversationAccess, ConversationAccess.conversation_id == Conversation.id).where(or_(
        Conversation.user_id == user_id,
        and_(ConversationAccess.partner_user_id == user_id, ConversationAccess.active == True),
    ))


def fresh_access(db, conversation_id):
    return db.exec(select(ConversationAccess).where(ConversationAccess.conversation_id == conversation_id).execution_options(populate_existing=True)).first()


def permitted(item, access, user_id):
    return bool(item and (item.user_id == user_id or (access and access.active and access.partner_user_id == user_id)))


def participant_ids(item, access):
    return sorted({item.user_id} | ({access.partner_user_id} if access and access.active and access.partner_user_id else set()))


def lock_people(db, ids):
    # All shared writes lock user rows in one global order before the session row.
    db.exec(select(User).where(User.id.in_(sorted(set(ids)))).order_by(User.id).with_for_update()).all()


def lock_conversation(db, conversation_id, user):
    item = db.get(Conversation, conversation_id)
    access = fresh_access(db, conversation_id)
    if not permitted(item, access, user.id):
        raise HTTPException(404, 'Conversa não encontrada')
    ids = participant_ids(item, access)
    lock_people(db, ids)
    item = db.exec(select(Conversation).where(Conversation.id == conversation_id).with_for_update().execution_options(populate_existing=True)).first()
    access = fresh_access(db, conversation_id)
    if not permitted(item, access, user.id):
        raise HTTPException(404, 'Conversa não encontrada')
    if not set(participant_ids(item, access)).issubset(ids):
        raise HTTPException(409, 'O acesso à conversa mudou. Atualize e revise.')
    return item, access


def owner_only(item, user):
    if item.user_id != user.id:
        raise HTTPException(403, 'Somente a conta que preparou a conversa pode alterar a preparação ou gerar convite.')


def token_hash(token):
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', token):
        raise HTTPException(404, 'Convite indisponível ou expirado')
    return hashlib.sha256(token.encode()).hexdigest()


def find_invitation(db, token):
    access = db.exec(select(ConversationAccess).where(ConversationAccess.invitation_hash == token_hash(token)).execution_options(populate_existing=True)).first()
    if not access or access.active or not access.invitation_expires or access.invitation_expires <= time.time():
        raise HTTPException(404, 'Convite indisponível ou expirado')
    item = db.get(Conversation, access.conversation_id)
    if not item:
        raise HTTPException(404, 'Convite indisponível ou expirado')
    return item, access


def account_label(db, user_id):
    person = db.get(User, user_id) if user_id else None
    return {'name': person.name, 'code': person.id[:8]} if person else None


def access_state(db, item, user, now):
    access = fresh_access(db, item.id)
    owner = item.user_id == user.id
    active = bool(access and access.active)
    invited = bool(access and access.invitation_hash and access.invitation_expires and access.invitation_expires > now)
    return {'role': 'owner' if owner else 'participant', 'mode': 'shared' if active else 'invited' if invited else 'private',
        'own_slot': access.owner_slot if owner and access else 1-access.owner_slot if access else None,
        'version': access.version if access else 0, 'policy_version': access.policy_version if access else 1,
        'owner_accepted_at': access.owner_accepted_at if access else None,
        'partner_accepted_at': access.partner_accepted_at if access else None,
        'invitation_expires': access.invitation_expires if invited and owner else None,
        'peer': account_label(db, access.partner_user_id if owner else item.user_id) if active else None,
        'audio_authorized': False,
        'audio': audio_state(db, item, access, user),
        'events': [{'action': event.action, 'created_at': event.created_at, 'policy_version': event.policy_version, 'actor': 'self' if event.actor_user_id == user.id else 'other'} for event in db.exec(select(ConversationAccessEvent).where(ConversationAccessEvent.conversation_id == item.id).order_by(ConversationAccessEvent.created_at.desc(), ConversationAccessEvent.id.desc()).limit(20)).all()]}


def audit_access(db, item, user, action):
    db.add(ConversationAccessEvent(conversation_id=item.id, actor_user_id=user.id, action=action))
