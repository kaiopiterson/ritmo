"""Numbered, additive migrations. Existing tables/columns are never recreated."""
import time
from sqlalchemy import insert, select, text, inspect
from sqlmodel import SQLModel
from .models import Project, TaskProject, FocusProject, SchemaMigration, Idea, Milestone, ProjectEntry
from .models import Conversation, ConversationTurn
from .models import ConversationAccess, ConversationAccessEvent
from .models import ConversationAudioConsent, ConversationAudioEvent
from .models import ConversationRecording, ConversationAudioBlock, ConversationAudioGap, AudioStorageQuota
from .models import ConversationTranscript, ConversationTranscriptReview, AccountTerms, FocusRecovery
from .models import PushSubscription, PushEvent, ProjectTaskCreation
from .models import GoogleIdentity, GoogleAuthFlow
from .models import TaskStep, TaskInterruption, WeeklyPractice
from .models import DayIntention, NextChoice, RoutineObservation
from .mcp_authorization import McpAuthorizationCode
from .mcp_tokens import McpToken, McpRefreshToken
from .mcp_consent import McpConsent
from .mcp_clients import McpClient


def migrate(engine):
    additions = [Project.__table__, TaskProject.__table__, FocusProject.__table__]
    growth = [Idea.__table__, Milestone.__table__, ProjectEntry.__table__]
    conversations = [Conversation.__table__, ConversationTurn.__table__]
    access = [ConversationAccess.__table__, ConversationAccessEvent.__table__]
    audio = [ConversationAudioConsent.__table__, ConversationAudioEvent.__table__]
    storage = [ConversationRecording.__table__, ConversationAudioBlock.__table__, ConversationAudioGap.__table__, AudioStorageQuota.__table__]
    transcripts = [ConversationTranscript.__table__, ConversationTranscriptReview.__table__]
    controlled = {table.name for table in additions + growth + conversations + access + audio + storage + transcripts + [AccountTerms.__table__,FocusRecovery.__table__,PushSubscription.__table__,PushEvent.__table__,ProjectTaskCreation.__table__,GoogleIdentity.__table__,GoogleAuthFlow.__table__,TaskStep.__table__,TaskInterruption.__table__,WeeklyPractice.__table__,DayIntention.__table__,NextChoice.__table__,RoutineObservation.__table__,McpAuthorizationCode.__table__,McpToken.__table__,McpRefreshToken.__table__,McpConsent.__table__,McpClient.__table__]} | {SchemaMigration.__tablename__}
    with engine.begin() as connection:
        if engine.dialect.name == 'postgresql':
            connection.execute(text('SELECT pg_advisory_xact_lock(734821907)'))
        # Bootstrap the legacy schema only where absent, preserving deployed data.
        SQLModel.metadata.create_all(connection, tables=[table for table in SQLModel.metadata.sorted_tables if table.name not in controlled])
        SchemaMigration.__table__.create(connection, checkfirst=True)
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 1)).first() is None:
            for table in additions:
                table.create(connection, checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=1, applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 2)).first() is None:
            for table in growth:
                table.create(connection, checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=2, applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 3)).first() is None:
            for table in conversations:
                table.create(connection, checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=3, applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 4)).first() is None:
            for table in access:
                table.create(connection, checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=4, applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 5)).first() is None:
            for table in audio:
                table.create(connection, checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=5, applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 6)).first() is None:
            for table in storage:
                table.create(connection, checkfirst=True)
            if connection.execute(select(AudioStorageQuota.id).where(AudioStorageQuota.id == 1)).first() is None:
                connection.execute(insert(AudioStorageQuota).values(id=1, stored_bytes=0))
            connection.execute(insert(SchemaMigration).values(version=6, applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 7)).first() is None:
            for table in transcripts:
                table.create(connection, checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=7, applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 8)).first() is None:
            AccountTerms.__table__.create(connection, checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=8, applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 9)).first() is None:
            FocusRecovery.__table__.create(connection,checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=9,applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 10)).first() is None:
            if 'surface' not in {c['name'] for c in inspect(connection).get_columns('assistantmessage')}:
                connection.execute(text("ALTER TABLE assistantmessage ADD COLUMN surface VARCHAR NOT NULL DEFAULT 'overview'"))
            connection.execute(text('CREATE INDEX IF NOT EXISTS ix_assistantmessage_surface ON assistantmessage (surface)'))
            connection.execute(insert(SchemaMigration).values(version=10,applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 11)).first() is None:
            # Web Push: device subscriptions and an idempotent reminder outbox.
            PushSubscription.__table__.create(connection,checkfirst=True)
            PushEvent.__table__.create(connection,checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=11,applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 12)).first() is None:
            ProjectTaskCreation.__table__.create(connection,checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=12,applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 13)).first() is None:
            if 'password_login_enabled' not in {c['name'] for c in inspect(connection).get_columns('user')}:
                connection.execute(text('ALTER TABLE "user" ADD COLUMN password_login_enabled BOOLEAN NOT NULL DEFAULT TRUE'))
            if 'auth_provider' not in {c['name'] for c in inspect(connection).get_columns('loginsession')}:
                connection.execute(text("ALTER TABLE loginsession ADD COLUMN auth_provider VARCHAR NOT NULL DEFAULT 'password'"))
            GoogleIdentity.__table__.create(connection,checkfirst=True)
            GoogleAuthFlow.__table__.create(connection,checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=13,applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 14)).first() is None:
            # Organizer: first steps, resume points and the optional weekly review. Additive only.
            TaskStep.__table__.create(connection,checkfirst=True)
            TaskInterruption.__table__.create(connection,checkfirst=True)
            WeeklyPractice.__table__.create(connection,checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=14,applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 15)).first() is None:
            # Planning: preparation time, fixed commitments, unknown duration, tracked routines,
            # tomorrow's first action, the next activity chosen in a transition and routine durations.
            task_columns = {c['name'] for c in inspect(connection).get_columns('task')}
            if 'prep_minutes' not in task_columns:
                connection.execute(text('ALTER TABLE task ADD COLUMN prep_minutes INTEGER'))
            if 'fixed_time' not in task_columns:
                connection.execute(text('ALTER TABLE task ADD COLUMN fixed_time BOOLEAN NOT NULL DEFAULT FALSE'))
            if 'prep_reminder' not in task_columns:
                connection.execute(text('ALTER TABLE task ADD COLUMN prep_reminder BOOLEAN NOT NULL DEFAULT FALSE'))
            if 'duration_unknown' not in task_columns:
                connection.execute(text('ALTER TABLE task ADD COLUMN duration_unknown BOOLEAN NOT NULL DEFAULT FALSE'))
            if 'track_duration' not in {c['name'] for c in inspect(connection).get_columns('routine')}:
                connection.execute(text('ALTER TABLE routine ADD COLUMN track_duration BOOLEAN NOT NULL DEFAULT FALSE'))
            DayIntention.__table__.create(connection,checkfirst=True)
            NextChoice.__table__.create(connection,checkfirst=True)
            RoutineObservation.__table__.create(connection,checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=15,applied_at=time.time()))
        if connection.execute(select(SchemaMigration.version).where(SchemaMigration.version == 16)).first() is None:
            McpAuthorizationCode.__table__.create(connection, checkfirst=True)
            McpToken.__table__.create(connection, checkfirst=True)
            McpRefreshToken.__table__.create(connection, checkfirst=True)
            McpConsent.__table__.create(connection, checkfirst=True)
            McpClient.__table__.create(connection, checkfirst=True)
            connection.execute(insert(SchemaMigration).values(version=16, applied_at=time.time()))
        # Privacy-preserving dumps omit audio payloads, metadata and its quota.
        # A restored ledger still needs an empty quota row to start fresh.
        if connection.execute(select(AudioStorageQuota.id).where(AudioStorageQuota.id == 1)).first() is None:
            connection.execute(insert(AudioStorageQuota).values(id=1, stored_bytes=0))
