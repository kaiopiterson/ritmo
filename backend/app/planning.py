"""Shared day rules: available window, preparation, the first action chosen in advance,
the next activity chosen in a transition, day capacity and routine durations.

Web and Android read the results from /state and /plan, so both show the same numbers.
Three concepts stay separate:
- "Janela disponível": free time until the next commitment (or until preparation starts).
- "Duração prevista": the estimate the person wrote for an activity.
- "Tempo de foco": time measured by the timer.

Titles, notes and steps are personal content: never logged, never sent in notifications,
never added to automatic assistant calls.
"""
import time
from datetime import date, datetime, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field as PField, field_validator
from sqlalchemy import func
from sqlmodel import Session, select
from . import focus_policy
from .assistant_context import get_profile
from .models import (DayIntention, FocusLog, NextChoice, Routine, RoutineObservation, Task, TaskStep, User)

OBSERVATIONS_PER_ROUTINE = 5


# ---------------------------------------------------------------- time helpers

def account_tz(db, user):
    return ZoneInfo(get_profile(db, user).timezone)


def local_date(tz, seconds):
    return datetime.fromtimestamp(seconds, tz).date()


def day_start(tz, day):
    return datetime(day.year, day.month, day.day, tzinfo=tz).timestamp()


def day_end(tz, seconds):
    """Next local midnight after `seconds` (end of that local day)."""
    return day_start(tz, local_date(tz, seconds) + timedelta(days=1))


def prep_seconds(task):
    return max(0, task.prep_minutes or 0) * 60


def prep_start(task):
    return task.scheduled_at - prep_seconds(task)


# ---------------------------------------------------------------- feature 1 and 6: window until the next commitment

def day_window(db, user, now, timer=None, tasks=None):
    """Next commitment and the free window before it (or before its preparation).

    Eligible: a pending scheduled activity that has not started yet and whose preparation (or start)
    falls before the end of today in the account zone. A fixed commitment wins; without one, the
    next scheduled activity is used and labelled as such. Returns None when nothing is eligible.
    """
    tz = account_tz(db, user)
    end_today = day_end(tz, now)
    tasks = tasks if tasks is not None else db.exec(select(Task).where(Task.user_id == user.id, Task.status == 'pending',
        Task.scheduled_at != None)).all()  # noqa: E711
    active = timer.task_id if timer is not None and timer.phase != 'idle' else None
    eligible = [t for t in tasks if t.status == 'pending' and t.scheduled_at is not None and t.id != active
        and t.scheduled_at > now and prep_start(t) < end_today]
    if not eligible:
        return None
    fixed = [t for t in eligible if t.fixed_time]
    pool = fixed or eligible
    task = min(pool, key=lambda t: (prep_start(t), t.scheduled_at, t.id))
    limit_at = prep_start(task)
    # Another scheduled activity may start (or need preparation) before the fixed commitment.
    # The free window ends at the earliest of them; overlaps are not counted twice.
    window_until = max(now, min(prep_start(t) for t in eligible))
    preparing = bool(task.prep_minutes) and limit_at <= now < task.scheduled_at
    return {
        'task_id': task.id,
        'kind': 'fixed' if task.fixed_time else 'scheduled',
        'starts_at': task.scheduled_at,
        'prep_minutes': task.prep_minutes or 0,
        'prep_starts_at': limit_at if task.prep_minutes else None,
        # The line in Meu dia counts down to limit_at (preparation start, or the start itself).
        'limit_at': limit_at,
        'preparing': preparing,
        'window_until': window_until,
        # Rounded down: never promise a minute that is not there.
        'window_minutes': int(max(0, window_until - now) // 60),
        'timezone': tz.key,
    }


def short_eligible(tasks, window_minutes, exclude=()):
    """Activities that fit in a short window, by total planned duration (feature 2).

    Unknown duration is never eligible. Fixed commitments are not suggested as filler.
    """
    found = [t for t in tasks if t.status == 'pending' and not t.duration_unknown and not t.fixed_time
        and t.id not in exclude and t.minutes <= window_minutes]
    return sorted(found, key=lambda t: (t.priority, -t.minutes, t.created_at, t.id))


# ---------------------------------------------------------------- feature 8: capacity and contiguous placement

def merge(intervals):
    merged = []
    for start, end in sorted(i for i in intervals if i[1] > i[0]):
        if merged and start <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], end)
        else:
            merged.append([start, end])
    return merged


def gaps(start, end, busy):
    free, cursor = [], start
    for b_start, b_end in merge(busy):
        if b_end <= cursor:
            continue
        if b_start >= end:
            break
        if b_start > cursor:
            free.append([cursor, min(b_start, end)])
        cursor = max(cursor, b_end)
    if cursor < end:
        free.append([cursor, end])
    return free


def commitment_interval(task):
    reserved = focus_policy.plan(task.minutes, task.break_minutes)['reserved_minutes'] * 60
    return [prep_start(task), task.scheduled_at + reserved]


def plan_day(db, user, timer, now, start, end=None, exclude=(), today_minutes=None):
    """Proposal changes plus a capacity summary for the window [start, end).

    Fixed commitments (and their preparation) stay where they are and are skipped. Other pending
    activities are placed first-fit in contiguous free time, so two 10-minute gaps never hold a
    20-minute block. "Parte de hoje" only changes the time reserved today; the activity keeps its
    total planned duration.
    """
    tz = account_tz(db, user)
    today_minutes = today_minutes or {}
    start = max(start, focus_policy.available_after_session(db, user, timer, now))
    end = end if end and end > start else day_end(tz, start)
    pending = [t for t in db.exec(select(Task).where(Task.user_id == user.id, Task.status == 'pending')).all()
        if not (timer.phase != 'idle' and t.id == timer.task_id)]
    fixed = [t for t in pending if t.fixed_time and t.scheduled_at is not None]
    busy = merge([commitment_interval(t) for t in fixed] + [[now, start]])
    free = gaps(start, end, busy)
    free_seconds = sum(b - a for a, b in free)
    movable = [t for t in pending if not t.fixed_time and t.id not in exclude]
    unknown = [t for t in movable if t.duration_unknown]
    movable = [t for t in movable if not t.duration_unknown]
    movable.sort(key=lambda t: (t.priority, t.scheduled_at or float('inf'), t.created_at, t.id))
    slots = [list(g) for g in free]
    changes, items = [], []
    overflow_cursor = max([end] + [b for _, b in busy])
    for task in movable:
        minutes = min(task.minutes, max(1, int(today_minutes.get(task.id, task.minutes))))
        reserved = focus_policy.plan(minutes, task.break_minutes)['reserved_minutes'] * 60 + prep_seconds(task)
        placed = None
        for slot in slots:
            if slot[1] - slot[0] >= reserved:
                placed = slot[0]
                slot[0] += reserved
                break
        fits = placed is not None
        if not fits:
            placed = overflow_cursor
            overflow_cursor += reserved
        scheduled = placed + prep_seconds(task)
        changes.append({'action': 'edit', 'task_id': task.id, 'title': task.title, 'values': {'scheduled_at': scheduled}})
        items.append({'task_id': task.id, 'minutes': task.minutes, 'minutes_today': minutes,
            'reserved_seconds': reserved, 'scheduled_at': scheduled, 'fits': fits})
    largest = max([b - a for a, b in free], default=0)
    capacity = {
        'timezone': tz.key,
        'window_start': start,
        'window_end': end,
        'free_seconds': int(free_seconds),
        'largest_gap_seconds': int(largest),
        'busy': [{'start': a, 'end': b} for a, b in busy if b > start and a < end],
        'fixed_count': len([t for t in fixed if commitment_interval(t)[1] > start and commitment_interval(t)[0] < end]),
        'focus_seconds': sum(i['minutes_today'] * 60 for i in items),
        'reserved_seconds': sum(i['reserved_seconds'] for i in items),
        'unknown_count': len(unknown),
        'overflow_count': len([i for i in items if not i['fits']]),
        'items': items,
    }
    return changes, capacity


# ---------------------------------------------------------------- feature 3 and 7: chosen first actions

def intention_value(db, row):
    task = db.get(Task, row.task_id)
    step = db.get(TaskStep, row.step_id) if row.step_id else None
    available = bool(task and task.status == 'pending')
    return {'day': row.day.isoformat(), 'task_id': row.task_id if available else None, 'available': available,
        'step_id': step.id if step and available else None, 'step_text': step.text if step and available else None,
        'acknowledged': row.acknowledged_at is not None, 'version': row.version}


def planning_state(db, user, now, timer, tasks):
    tz = account_tz(db, user)
    today = local_date(tz, now)
    intentions = {}
    for label, day in (('today', today), ('tomorrow', today + timedelta(days=1))):
        row = db.get(DayIntention, (user.id, day))
        intentions[label] = intention_value(db, row) if row else None
    choice = db.get(NextChoice, user.id)
    choice_task = db.get(Task, choice.task_id) if choice else None
    observations = {}
    for row in db.exec(select(RoutineObservation).where(RoutineObservation.user_id == user.id)
            .order_by(RoutineObservation.completed_at.desc()).limit(200)).all():
        bucket = observations.setdefault(row.routine_id, [])
        if len(bucket) < OBSERVATIONS_PER_ROUTINE:
            bucket.append(observation_value(row))
    return {
        'account_timezone': tz.key,
        'account_today': today.isoformat(),
        'day_window': day_window(db, user, now, timer, [t for t in tasks if t.status == 'pending']),
        'day_intentions': intentions,
        'next_choice': {'task_id': choice.task_id, 'created_at': choice.created_at}
            if choice and choice_task and choice_task.status == 'pending' else None,
        'routine_observations': observations,
    }


def observation_value(row):
    return {'task_id': row.task_id, 'routine_id': row.routine_id, 'estimate_minutes': row.estimate_minutes,
        'focus_minutes': row.focus_seconds // 60, 'focus_seconds': row.focus_seconds,
        'reported_minutes': row.reported_minutes, 'completed_at': row.completed_at}


# ---------------------------------------------------------------- feature 9: tracked routine durations

def focus_total(db, user, task):
    return int(db.exec(select(func.coalesce(func.sum(FocusLog.seconds), 0)).where(
        FocusLog.user_id == user.id, FocusLog.task_id == task.id)).one())


def record_completion(db, user, task, now):
    """One observation per completed occurrence of a tracked routine. Repeating changes nothing."""
    if not task.routine_id:
        return None
    routine = db.get(Routine, task.routine_id)
    if not routine or routine.user_id != user.id or not routine.track_duration:
        return None
    row = db.get(RoutineObservation, task.id)
    if row:
        return row
    # The estimate is a snapshot: changing the activity or the routine later keeps this record as it was.
    row = RoutineObservation(task_id=task.id, user_id=user.id, routine_id=routine.id, estimate_minutes=task.minutes,
        focus_seconds=focus_total(db, user, task), completed_at=now)
    db.add(row)
    return row


# ---------------------------------------------------------------- routes

class IntentionIn(BaseModel):
    request_id: UUID
    day: date
    task_id: str = PField(min_length=1, max_length=80)
    step_id: str | None = PField(default=None, max_length=80)
    step_text: str | None = PField(default=None, max_length=200)
    expected_version: int | None = PField(default=None, ge=0)

    @field_validator('step_text')
    @classmethod
    def one_line(cls, value):
        if value is None:
            return None
        value = ' '.join(value.split())
        return value or None


class AcknowledgeIn(BaseModel):
    day: date


class NextChoiceIn(BaseModel):
    task_id: str = PField(min_length=1, max_length=80)


class DurationIn(BaseModel):
    minutes: int | None = PField(default=None, ge=1, le=1440)


def create_router(db_session, current_user, touch):
    router = APIRouter()

    def pending_task(db, task_id, user):
        task = db.get(Task, task_id)
        if not task or task.user_id != user.id or task.status == 'deleted':
            raise HTTPException(404, 'Atividade não encontrada')
        if task.status != 'pending':
            raise HTTPException(409, 'Esta atividade já foi concluída.')
        return task

    def valid_day(db, user, day):
        today = local_date(account_tz(db, user), time.time())
        if day < today or day > today + timedelta(days=1):
            raise HTTPException(400, 'Escolha hoje ou amanhã.')
        return day

    @router.put('/day-intention')
    def save_intention(body: IntentionIn, db: Session = Depends(db_session), user: User = Depends(current_user)):
        day = valid_day(db, user, body.day)
        row = db.get(DayIntention, (user.id, day))
        if row and row.request_id == str(body.request_id):
            return {'intention': intention_value(db, row), 'replayed': True}
        if row and body.expected_version is not None and row.version != body.expected_version:
            raise HTTPException(409, 'Essa escolha mudou em outro dispositivo. Atualize e revise.')
        task = pending_task(db, body.task_id, user)
        step_id = None
        if body.step_id:
            step = db.get(TaskStep, body.step_id)
            if not step or step.user_id != user.id or step.task_id != task.id:
                raise HTTPException(404, 'Passo não encontrado')
            step_id = step.id
            if body.step_text and body.step_text != step.text:
                step_id = None
        if body.step_text and not step_id:
            # The request id doubles as the new step id, so a resend never creates a second step.
            step = db.get(TaskStep, str(body.request_id))
            if not step:
                step = TaskStep(id=str(body.request_id), user_id=user.id, task_id=task.id, text=body.step_text, origin='where_to_start')
                db.add(step)
                db.flush()
            step_id = step.id
        if row is None:
            row = DayIntention(user_id=user.id, day=day, task_id=task.id, request_id=str(body.request_id))
        row.task_id, row.step_id, row.request_id = task.id, step_id, str(body.request_id)
        row.acknowledged_at = None
        row.version += 1
        db.add(row)
        touch(db, user)
        db.commit()
        return {'intention': intention_value(db, row), 'replayed': False}

    @router.post('/day-intention/acknowledge')
    def acknowledge(body: AcknowledgeIn, db: Session = Depends(db_session), user: User = Depends(current_user)):
        row = db.get(DayIntention, (user.id, body.day))
        if not row:
            return {'ok': True}
        if row.acknowledged_at is None:
            row.acknowledged_at = time.time()
            row.version += 1
            db.add(row)
            touch(db, user)
            db.commit()
        return {'ok': True}

    @router.delete('/day-intention/{day}')
    def remove_intention(day: date, db: Session = Depends(db_session), user: User = Depends(current_user)):
        row = db.get(DayIntention, (user.id, day))
        if row:
            db.delete(row)
            touch(db, user)
            db.commit()
        return {'ok': True}

    @router.put('/next-choice')
    def choose_next(body: NextChoiceIn, db: Session = Depends(db_session), user: User = Depends(current_user)):
        task = pending_task(db, body.task_id, user)
        row = db.get(NextChoice, user.id) or NextChoice(user_id=user.id, task_id=task.id)
        row.task_id, row.created_at = task.id, time.time()
        db.add(row)
        touch(db, user)
        db.commit()
        # Choosing never starts a timer.
        return {'next_choice': {'task_id': row.task_id, 'created_at': row.created_at}}

    @router.delete('/next-choice')
    def clear_next(db: Session = Depends(db_session), user: User = Depends(current_user)):
        row = db.get(NextChoice, user.id)
        if row:
            db.delete(row)
            touch(db, user)
            db.commit()
        return {'ok': True}

    @router.put('/tasks/{task_id}/duration')
    def report_duration(task_id: str, body: DurationIn, db: Session = Depends(db_session), user: User = Depends(current_user)):
        task = db.get(Task, task_id)
        if not task or task.user_id != user.id or task.status == 'deleted':
            raise HTTPException(404, 'Atividade não encontrada')
        if task.status != 'done':
            raise HTTPException(409, 'Conclua a atividade antes de informar quanto tempo levou.')
        row = db.get(RoutineObservation, task.id) or record_completion(db, user, task, task.completed_at or time.time())
        if not row:
            raise HTTPException(409, 'Esta rotina não acompanha a duração.')
        # Same value again is a no-op; a new value replaces the reported total of this occurrence only.
        row.reported_minutes = body.minutes
        db.add(row)
        touch(db, user)
        db.commit()
        return {'observation': observation_value(row)}

    return router


def clear_choice_for(db, user_id, task_id):
    row = db.get(NextChoice, user_id)
    if row and row.task_id == task_id:
        db.delete(row)

