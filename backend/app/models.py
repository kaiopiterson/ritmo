import time
from datetime import date
from uuid import uuid4
from sqlmodel import SQLModel, Field
from sqlalchemy import UniqueConstraint, Column, LargeBinary


def uid():
    return str(uuid4())


class User(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    email: str = Field(index=True, unique=True)
    name: str
    password: str
    revision: int = 0
    password_login_enabled: bool = True


class AccountTerms(SQLModel, table=True):
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    version: int = 1
    accepted_at: float = Field(default_factory=time.time)


class LoginSession(SQLModel, table=True):
    id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    expires: float
    auth_provider: str = 'password'


class Category(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    name: str
    color: str = '#658a76'


class Routine(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    name: str
    description: str = ''
    track_duration: bool = False


class Task(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    title: str
    notes: str = ''
    category_id: str | None = Field(default=None, foreign_key='category.id')
    routine_id: str | None = Field(default=None, foreign_key='routine.id')
    minutes: int = 30
    break_minutes: int = 5
    priority: int = 2
    scheduled_at: float | None = None
    status: str = 'pending'
    created_at: float = Field(default_factory=time.time)
    completed_at: float | None = None
    # Migration 15: optional planning details. Absent values keep the previous behavior.
    prep_minutes: int | None = None
    prep_reminder: bool = False
    fixed_time: bool = False
    duration_unknown: bool = False


class Timer(SQLModel, table=True):
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    task_id: str | None = Field(default=None, foreign_key='task.id')
    phase: str = 'idle'
    running: bool = False
    started_at: float | None = None
    ends_at: float | None = None
    remaining: float = 0
    elapsed: float = 0
    cycle_id: str = Field(default_factory=uid)
    version: int = 0


class FocusRecovery(SQLModel, table=True):
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    until: float = 0


class FocusLog(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    task_id: str = Field(foreign_key='task.id')
    seconds: int
    ended_at: float = Field(default_factory=time.time)
    cycle_id: str = Field(index=True, unique=True)


class Proposal(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    revision: int
    changes: str
    summary: str
    expires: float
    applied: bool = False


class AssistantProfile(SQLModel, table=True):
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    goal: str = ''
    preferences: str = ''
    timezone: str = 'America/Sao_Paulo'
    provider_mode: str = 'default'


class AssistantMessage(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    role: str
    content: str
    surface: str = Field(default='overview',index=True)
    created_at: float = Field(default_factory=time.time, index=True)


class OpenAIConnection(SQLModel, table=True):
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    encrypted_key: str
    last_four: str
    model: str = 'gpt-4.1-mini'
    enabled: bool = True


class AssistantBudget(SQLModel, table=True):
    id: str = Field(primary_key=True)
    used: int = 0
    expires: float = Field(index=True)


class Project(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    name: str
    outcome: str
    starts_on: date
    due_on: date
    timezone: str = 'America/Sao_Paulo'
    next_task_id: str | None = Field(default=None, foreign_key='task.id')
    version: int = 0
    created_at: float = Field(default_factory=time.time)


class TaskProject(SQLModel, table=True):
    task_id: str = Field(primary_key=True, foreign_key='task.id')
    user_id: str = Field(index=True, foreign_key='user.id')
    project_id: str = Field(index=True, foreign_key='project.id')


class FocusProject(SQLModel, table=True):
    # Snapshot at cycle start, including unassigned cycles. Moving a task never moves old time.
    cycle_id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    project_id: str | None = Field(default=None, index=True, foreign_key='project.id')


class SchemaMigration(SQLModel, table=True):
    version: int = Field(primary_key=True)
    applied_at: float = Field(default_factory=time.time)


class Idea(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    title: str
    description: str = ''
    status: str = 'saved'
    project_id: str | None = Field(default=None, foreign_key='project.id')
    version: int = 0
    created_at: float = Field(default_factory=time.time)


class Milestone(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    project_id: str = Field(index=True, foreign_key='project.id')
    title: str
    criterion: str
    done: bool = False
    archived: bool = False
    version: int = 0
    completed_at: float | None = None
    created_at: float = Field(default_factory=time.time)


class ProjectEntry(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    project_id: str = Field(index=True, foreign_key='project.id')
    kind: str
    content: str
    created_at: float = Field(default_factory=time.time, index=True)


class Conversation(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    participant_a: str
    participant_b: str
    topic: str
    minutes_a: int = 15
    minutes_b: int = 15
    first_speaker: int = 0
    status: str = 'draft'
    speaker: int = 0
    turn_number: int = 0
    turn_started_at: float | None = None
    turn_ends_at: float | None = None
    turn_elapsed: float = 0
    remaining: float = 0
    started_at: float | None = None
    ended_at: float | None = None
    version: int = 0
    created_at: float = Field(default_factory=time.time)


class ConversationTurn(SQLModel, table=True):
    __table_args__ = (UniqueConstraint('conversation_id', 'number'),)
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    conversation_id: str = Field(index=True, foreign_key='conversation.id')
    number: int
    speaker: int
    planned_seconds: int
    elapsed_seconds: float = 0
    started_at: float
    ended_at: float | None = None


class ConversationAccess(SQLModel, table=True):
    conversation_id: str = Field(primary_key=True, foreign_key='conversation.id')
    owner_slot: int = 0
    partner_user_id: str | None = Field(default=None, index=True, foreign_key='user.id')
    active: bool = False
    invitation_hash: str | None = Field(default=None, unique=True, index=True)
    invitation_expires: float | None = None
    owner_accepted_at: float | None = None
    partner_accepted_at: float | None = None
    policy_version: int = 1
    version: int = 0


class ConversationAccessEvent(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    conversation_id: str = Field(index=True, foreign_key='conversation.id')
    actor_user_id: str = Field(foreign_key='user.id')
    action: str
    policy_version: int = 1
    created_at: float = Field(default_factory=time.time)


class ConversationAudioConsent(SQLModel, table=True):
    conversation_id: str = Field(primary_key=True, foreign_key='conversation.id')
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    access_version: int
    policy_version: int
    allow_recording: bool = False
    allow_transcription: bool = False
    version: int = 0
    updated_at: float = Field(default_factory=time.time)


class ConversationAudioEvent(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    conversation_id: str = Field(index=True, foreign_key='conversation.id')
    user_id: str = Field(foreign_key='user.id')
    access_version: int
    policy_version: int
    action: str
    allow_recording: bool = False
    allow_transcription: bool = False
    created_at: float = Field(default_factory=time.time)


class ConversationRecording(SQLModel, table=True):
    id: str = Field(primary_key=True)
    conversation_id: str = Field(index=True, foreign_key='conversation.id')
    recorder_user_id: str = Field(index=True, foreign_key='user.id')
    access_version: int
    policy_version: int
    writer_hash: str
    mime_type: str
    status: str = 'recording'
    stop_reason: str | None = None
    next_sequence: int = 0
    last_offset_ms: int = 0
    observed_offset_ms: int = 0
    stored_bytes: int = 0
    created_at: float = Field(default_factory=time.time)
    last_seen_at: float = Field(default_factory=time.time)
    expires_at: float
    ended_at: float | None = None


class ConversationAudioBlock(SQLModel, table=True):
    recording_id: str = Field(primary_key=True, foreign_key='conversationrecording.id')
    sequence: int = Field(primary_key=True)
    start_ms: int
    end_ms: int
    digest: str
    byte_count: int
    ciphertext: bytes | None = Field(default=None, sa_column=Column(LargeBinary, nullable=True))
    created_at: float = Field(default_factory=time.time)


class ConversationAudioGap(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    recording_id: str = Field(index=True, foreign_key='conversationrecording.id')
    start_ms: int
    end_ms: int | None = None
    reason: str


class AudioStorageQuota(SQLModel, table=True):
    id: int = Field(default=1, primary_key=True)
    stored_bytes: int = 0


class ConversationTranscript(SQLModel, table=True):
    recording_id: str = Field(primary_key=True, foreign_key='conversationrecording.id')
    status: str = 'queued'
    version: int = 0
    access_version: int
    policy_version: int
    ciphertext: bytes | None = Field(default=None, sa_column=Column(LargeBinary, nullable=True))
    error_code: str | None = None
    requested_at: float = Field(default_factory=time.time)
    processing_at: float | None = None
    expires_at: float


class ConversationTranscriptReview(SQLModel, table=True):
    recording_id: str = Field(primary_key=True, foreign_key='conversationrecording.id')
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    transcript_version: int
    reviewed_at: float = Field(default_factory=time.time)


class PushSubscription(SQLModel, table=True):
    """Browser push endpoint for one device. Keys are public subscription material, not secrets."""
    id: str = Field(default_factory=uid, primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    endpoint: str = Field(unique=True, max_length=1024)
    p256dh: str = Field(max_length=128)
    auth: str = Field(max_length=64)
    created_at: float = Field(default_factory=time.time)
    last_success_at: float | None = None
    failures: int = 0


class PushEvent(SQLModel, table=True):
    """Outbox of reminder events; the key makes each reminder idempotent."""
    key: str = Field(primary_key=True, max_length=200)
    user_id: str = Field(index=True, foreign_key='user.id')
    kind: str = Field(max_length=40)
    event_at: float = Field(index=True)
    created_at: float = Field(default_factory=time.time)
    sent_at: float | None = Field(default=None, index=True)


class ProjectTaskCreation(SQLModel, table=True):
    """Receipt for a retried create-and-link request; contains no task content."""
    id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    project_id: str = Field(foreign_key='project.id')
    task_id: str = Field(foreign_key='task.id')
    fingerprint: str
    created_at: float = Field(default_factory=time.time)


class GoogleIdentity(SQLModel, table=True):
    subject: str = Field(primary_key=True, max_length=255)
    user_id: str = Field(unique=True, index=True, foreign_key='user.id')
    email: str = Field(max_length=254)
    linked_at: float = Field(default_factory=time.time)


class GoogleAuthFlow(SQLModel, table=True):
    state_hash: str = Field(primary_key=True)
    browser_hash: str
    intent: str
    owner_user_id: str | None = Field(default=None, foreign_key='user.id')
    session_hash: str | None = None
    accepted_terms_version: int | None = None
    code_verifier: str
    nonce_hash: str
    status: str = 'pending'
    subject: str | None = None
    email: str | None = None
    name: str | None = None
    expires_at: float = Field(index=True)


class TaskStep(SQLModel, table=True):
    """Observable first step saved on an activity. Finishing it never finishes the activity."""
    id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    task_id: str = Field(index=True, foreign_key='task.id')
    text: str = Field(max_length=200)
    origin: str = Field(default='too_big', max_length=20)
    done: bool = False
    done_at: float | None = None
    archived: bool = False
    version: int = 0
    created_at: float = Field(default_factory=time.time, index=True)


class TaskInterruption(SQLModel, table=True):
    """One interruption episode on one activity; the id is the client's request id (idempotent).

    The note is personal content: it is never logged, sent in notifications or given to the AI.
    """
    id: str = Field(primary_key=True)
    user_id: str = Field(index=True, foreign_key='user.id')
    task_id: str = Field(index=True, foreign_key='task.id')
    note: str = Field(default='', max_length=500)
    paused_timer: bool = False
    created_at: float = Field(default_factory=time.time, index=True)
    resumed_at: float | None = None


class WeeklyPractice(SQLModel, table=True):
    """Optional skill chosen for a week and the optional answer to 'what is worth repeating'."""
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    week_start: date = Field(primary_key=True)
    skill: str | None = Field(default=None, max_length=20)
    repeat_note: str = Field(default='', max_length=280)
    version: int = 0
    updated_at: float = Field(default_factory=time.time)


class DayIntention(SQLModel, table=True):
    """First action chosen in advance for one local day of the account. Old days are simply ignored."""
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    day: date = Field(primary_key=True)
    task_id: str = Field(foreign_key='task.id')
    step_id: str | None = Field(default=None, foreign_key='taskstep.id')
    request_id: str = Field(max_length=40)
    acknowledged_at: float | None = None
    version: int = 0
    created_at: float = Field(default_factory=time.time)


class NextChoice(SQLModel, table=True):
    """Activity left chosen while ending another one. Choosing never starts a timer."""
    user_id: str = Field(primary_key=True, foreign_key='user.id')
    task_id: str = Field(foreign_key='task.id')
    created_at: float = Field(default_factory=time.time)


class RoutineObservation(SQLModel, table=True):
    """One completed occurrence of a tracked routine: estimate at the time, reported total and measured focus."""
    task_id: str = Field(primary_key=True, foreign_key='task.id')
    user_id: str = Field(index=True, foreign_key='user.id')
    routine_id: str = Field(index=True, foreign_key='routine.id')
    estimate_minutes: int
    focus_seconds: int = 0
    reported_minutes: int | None = None
    completed_at: float = Field(default_factory=time.time, index=True)
