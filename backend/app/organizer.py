"""Personal organizer: first steps, resume points after interruptions and an optional weekly review.

Everything here works without AI, reminders or a running timer. Notes written by the person
(steps, resume points, the weekly answer) are personal content: they are never logged, never
placed in push notifications and never added to the assistant context.
"""
import time
from datetime import date, datetime, timedelta
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field as PField, field_validator
from sqlmodel import Session, select
from .assistant_context import get_profile
from .models import FocusLog, Task, TaskInterruption, TaskStep, User, WeeklyPractice

SKILLS = ('start', 'resume', 'finish')
STATE_LIMIT = 200


def _one_line(value: str) -> str:
    return ' '.join(value.split())


class StepIn(BaseModel):
    request_id: UUID
    text: str = PField(min_length=1, max_length=200)
    origin: Literal['too_big', 'where_to_start', 'try'] = 'too_big'

    @field_validator('text')
    @classmethod
    def nonblank(cls, value):
        value = _one_line(value)
        if not value:
            raise ValueError('Escreva o passo')
        return value


class StepChange(BaseModel):
    expected_version: int = PField(ge=0)
    done: bool | None = None
    archived: bool | None = None


class InterruptionIn(BaseModel):
    request_id: UUID
    note: str = PField(default='', max_length=500)
    pause: bool = True

    @field_validator('note')
    @classmethod
    def trimmed(cls, value):
        return value.strip()


class PracticeIn(BaseModel):
    week_start: date
    skill: Literal['start', 'resume', 'finish'] | None = None
    repeat_note: str = PField(default='', max_length=280)
    expected_version: int = PField(default=0, ge=0)

    @field_validator('repeat_note')
    @classmethod
    def trimmed(cls, value):
        return value.strip()


def step_value(step):
    return {key: getattr(step, key) for key in ('id', 'task_id', 'text', 'origin', 'done', 'done_at', 'archived', 'version', 'created_at')}


def interruption_value(item):
    return {key: getattr(item, key) for key in ('id', 'task_id', 'note', 'paused_timer', 'created_at', 'resumed_at')}


def organizer_state(db, user):
    """Steps and the latest resume point per pending activity, for Meu dia on any device."""
    pending = {task.id for task in db.exec(select(Task).where(Task.user_id == user.id, Task.status == 'pending')).all()}
    steps = db.exec(select(TaskStep).where(TaskStep.user_id == user.id, TaskStep.archived == False)  # noqa: E712
        .order_by(TaskStep.created_at.desc(), TaskStep.id).limit(STATE_LIMIT)).all()
    latest = {}
    for item in db.exec(select(TaskInterruption).where(TaskInterruption.user_id == user.id)
            .order_by(TaskInterruption.created_at.desc(), TaskInterruption.id).limit(STATE_LIMIT)).all():
        if item.task_id in pending and item.task_id not in latest:
            latest[item.task_id] = item
    return {
        'task_steps': [step_value(step) for step in steps if step.task_id in pending],
        # One entry per activity: the most recent episode. "open" means "Retomar daqui" was not used yet.
        'resume_points': [{**interruption_value(item), 'open': item.resumed_at is None} for item in latest.values()],
    }


def local_week(tz, now, offset):
    today = datetime.fromtimestamp(now, tz).date()
    start = today - timedelta(days=today.weekday()) + timedelta(weeks=offset)
    return start


def bounds(tz, start):
    begin = datetime(start.year, start.month, start.day, tzinfo=tz).timestamp()
    end_day = start + timedelta(days=7)
    end = datetime(end_day.year, end_day.month, end_day.day, tzinfo=tz).timestamp()
    return begin, end


def weekly_review(db, user, now, offset=0):
    profile = get_profile(db, user)
    tz = ZoneInfo(profile.timezone)
    start = local_week(tz, now, offset)
    begin, end = bounds(tz, start)
    local_day = lambda seconds: datetime.fromtimestamp(seconds, tz).date()
    episodes = db.exec(select(TaskInterruption).where(TaskInterruption.user_id == user.id,
        TaskInterruption.created_at >= begin, TaskInterruption.created_at < end)).all()
    same_day = [e for e in episodes if e.resumed_at is not None and local_day(e.resumed_at) == local_day(e.created_at)]
    later = [e for e in episodes if e.resumed_at is not None and local_day(e.resumed_at) != local_day(e.created_at)]
    activities = {e.task_id for e in episodes}
    activities_same_day = {e.task_id for e in same_day}
    steps_saved = db.exec(select(TaskStep).where(TaskStep.user_id == user.id, TaskStep.created_at >= begin, TaskStep.created_at < end)).all()
    steps_done = db.exec(select(TaskStep).where(TaskStep.user_id == user.id, TaskStep.done == True,  # noqa: E712
        TaskStep.done_at >= begin, TaskStep.done_at < end)).all()
    focus_seconds = sum(log.seconds for log in db.exec(select(FocusLog).where(FocusLog.user_id == user.id,
        FocusLog.ended_at >= begin, FocusLog.ended_at < end)).all())
    completed = db.exec(select(Task).where(Task.user_id == user.id, Task.status == 'done',
        Task.completed_at >= begin, Task.completed_at < end)).all()
    facts = {
        # Episodes: each "Fui interrompido" saved once (a retried request is the same episode).
        'interruptions': len(episodes),
        'interruptions_resumed_same_day': len(same_day),
        'interruptions_resumed_later': len(later),
        'interruptions_open': len(episodes) - len(same_day) - len(later),
        # Activities: distinct activities with at least one episode in the week.
        'interrupted_activities': len(activities),
        'activities_resumed_same_day': len(activities_same_day),
        'steps_saved': len(steps_saved),
        'steps_done': len(steps_done),
        'focus_seconds': int(focus_seconds),
        'completed_activities': len(completed),
    }
    practice = db.get(WeeklyPractice, (user.id, start))
    previous = db.exec(select(WeeklyPractice).where(WeeklyPractice.user_id == user.id, WeeklyPractice.week_start < start,
        WeeklyPractice.repeat_note != '').order_by(WeeklyPractice.week_start.desc())).first()
    return {
        'timezone': profile.timezone,
        'week_start': start.isoformat(),
        'week_end': (start + timedelta(days=6)).isoformat(),
        'week_offset': offset,
        'facts': facts,
        'has_records': any(facts.values()),
        'practice': {'skill': practice.skill if practice else None, 'repeat_note': practice.repeat_note if practice else '',
            'version': practice.version if practice else 0},
        'previous_repeat': {'week_start': previous.week_start.isoformat(), 'repeat_note': previous.repeat_note} if previous else None,
    }


def create_router(db_session, current_user, get_timer, pause_timer, touch):
    router = APIRouter()

    def owned_task(db, task_id, user):
        task = db.get(Task, task_id)
        if not task or task.user_id != user.id or task.status == 'deleted':
            raise HTTPException(404, 'Atividade não encontrada')
        return task

    @router.post('/tasks/{task_id}/steps')
    def save_step(task_id: str, body: StepIn, db: Session = Depends(db_session), user: User = Depends(current_user)):
        previous = db.get(TaskStep, str(body.request_id))
        if previous:
            if previous.user_id != user.id or previous.task_id != task_id:
                raise HTTPException(409, 'Este pedido já foi utilizado. Atualize e tente novamente.')
            return {'step': step_value(previous), 'replayed': True}
        task = owned_task(db, task_id, user)
        if task.status != 'pending':
            raise HTTPException(409, 'Esta atividade já foi concluída.')
        step = TaskStep(id=str(body.request_id), user_id=user.id, task_id=task.id, text=body.text, origin=body.origin, created_at=time.time())
        db.add(step)
        touch(db, user)
        db.commit()
        db.refresh(step)
        return {'step': step_value(step), 'replayed': False}

    @router.put('/steps/{step_id}')
    def change_step(step_id: str, body: StepChange, db: Session = Depends(db_session), user: User = Depends(current_user)):
        step = db.get(TaskStep, step_id)
        if not step or step.user_id != user.id:
            raise HTTPException(404, 'Passo não encontrado')
        if step.version != body.expected_version:
            raise HTTPException(409, 'Este passo mudou em outro dispositivo. Atualize e revise.')
        if body.done is not None and body.done != step.done:
            # Marking a step as done never finishes the activity; that needs an explicit conclusion.
            step.done = body.done
            step.done_at = time.time() if body.done else None
        if body.archived is not None:
            step.archived = body.archived
        step.version += 1
        db.add(step)
        touch(db, user)
        db.commit()
        return {'step': step_value(step)}

    @router.post('/tasks/{task_id}/interruptions')
    def interrupt(task_id: str, body: InterruptionIn, db: Session = Depends(db_session), user: User = Depends(current_user)):
        previous = db.get(TaskInterruption, str(body.request_id))
        if previous:
            if previous.user_id != user.id or previous.task_id != task_id:
                raise HTTPException(409, 'Este pedido já foi utilizado. Atualize e tente novamente.')
            # A retry is the same episode. Keep the text the person sees on screen.
            if body.note and body.note != previous.note:
                previous.note = body.note
                db.add(previous)
                db.commit()
            return {'interruption': interruption_value(previous), 'paused': previous.paused_timer, 'replayed': True}
        task = owned_task(db, task_id, user)
        if task.status != 'pending':
            raise HTTPException(409, 'Esta atividade já foi concluída.')
        timer = get_timer(db, user)
        paused = False
        if body.pause and timer.task_id == task.id and timer.phase == 'focus' and timer.running:
            pause_timer(timer, time.time())
            db.add(timer)
            paused = True
        item = TaskInterruption(id=str(body.request_id), user_id=user.id, task_id=task.id, note=body.note, paused_timer=paused, created_at=time.time())
        db.add(item)
        touch(db, user)
        db.commit()
        db.refresh(item)
        return {'interruption': interruption_value(item), 'paused': paused, 'replayed': False}

    @router.post('/interruptions/{interruption_id}/resume')
    def resume(interruption_id: str, db: Session = Depends(db_session), user: User = Depends(current_user)):
        item = db.get(TaskInterruption, interruption_id)
        if not item or item.user_id != user.id:
            raise HTTPException(404, 'Ponto de retomada não encontrado')
        now = time.time()
        # "Retomar daqui" closes every open episode of this activity at once; repeating it changes nothing.
        changed = False
        for row in db.exec(select(TaskInterruption).where(TaskInterruption.user_id == user.id,
                TaskInterruption.task_id == item.task_id, TaskInterruption.resumed_at == None)).all():  # noqa: E711
            row.resumed_at = now
            db.add(row)
            changed = True
        if changed:
            touch(db, user)
        timer = get_timer(db, user)
        db.commit()
        # The timer is never restarted here: the person confirms with the existing "Continuar".
        return {'task_id': item.task_id, 'timer_paused': timer.task_id == item.task_id and timer.phase == 'focus' and not timer.running}

    @router.get('/review')
    def review(week_offset: int = 0, db: Session = Depends(db_session), user: User = Depends(current_user)):
        if week_offset > 0 or week_offset < -52:
            raise HTTPException(400, 'Semana fora do intervalo disponível')
        result = weekly_review(db, user, time.time(), week_offset)
        db.commit()
        return result

    @router.put('/review/practice')
    def save_practice(body: PracticeIn, db: Session = Depends(db_session), user: User = Depends(current_user)):
        tz = ZoneInfo(get_profile(db, user).timezone)
        current = local_week(tz, time.time(), 0)
        if body.week_start.weekday() != 0 or body.week_start > current or body.week_start < current - timedelta(weeks=52):
            raise HTTPException(400, 'Semana inválida')
        row = db.get(WeeklyPractice, (user.id, body.week_start))
        if row is None:
            if body.expected_version != 0:
                raise HTTPException(409, 'A revisão mudou em outro dispositivo. Atualize e revise.')
            row = WeeklyPractice(user_id=user.id, week_start=body.week_start)
        elif row.version != body.expected_version:
            raise HTTPException(409, 'A revisão mudou em outro dispositivo. Atualize e revise.')
        row.skill = body.skill
        row.repeat_note = body.repeat_note
        row.version += 1
        row.updated_at = time.time()
        db.add(row)
        db.commit()
        return {'version': row.version}

    return router

