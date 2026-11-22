"""One planned activity, bounded focus blocks and persisted recovery time."""
import math
from fastapi import HTTPException
from sqlmodel import select
from sqlalchemy import func
from .models import FocusLog,FocusRecovery,Task

MAX_FOCUS_SECONDS=30*60
MIN_BREAK_MINUTES=5
# Stopping a block before this many seconds counts as a false start: time is logged, no recovery is imposed.
SHORT_FOCUS_GRACE_SECONDS=120


def plan(minutes,break_minutes=5,completed_seconds=0):
    total=minutes*60
    rest=max(MIN_BREAK_MINUTES,break_minutes)
    blocks=math.ceil(minutes/30)
    remaining=max(0,total-completed_seconds)
    next_seconds=min(MAX_FOCUS_SECONDS-completed_seconds%MAX_FOCUS_SECONDS,remaining) if remaining else MAX_FOCUS_SECONDS
    return {'total_minutes':minutes,'blocks':[min(30,minutes-i*30) for i in range(blocks)],
        'break_minutes':rest,'reserved_minutes':minutes+blocks*rest,
        'dedicated_seconds':completed_seconds,'remaining_seconds':remaining,
        'next_block_seconds':next_seconds,'block_number':min(blocks,completed_seconds//MAX_FOCUS_SECONDS+1),
        'planned_blocks':blocks,'extra_block':remaining==0}


def task_plan(db,user,task):
    completed=db.exec(select(func.coalesce(func.sum(FocusLog.seconds),0)).where(
        FocusLog.user_id==user.id,FocusLog.task_id==task.id)).one()
    return plan(task.minutes,task.break_minutes,int(completed))


def recovery_until(db,user):
    row=db.get(FocusRecovery,user.id)
    return row.until if row else 0


def require_recovered(db,user,now):
    until=recovery_until(db,user)
    if until>now:
        raise HTTPException(409,'Sua pausa ainda está em andamento. Respire, descanse e beba água. Depois você pode continuar.',
            headers={'Retry-After':str(math.ceil(until-now))})


def recover(db,user_id,focus_ended_at,break_minutes):
    until=focus_ended_at+max(MIN_BREAK_MINUTES,break_minutes)*60
    row=db.get(FocusRecovery,user_id) or FocusRecovery(user_id=user_id)
    row.until=max(row.until,until)
    db.add(row)


def available_after_session(db,user,timer,now):
    available=max(now,recovery_until(db,user))
    if timer.phase=='idle' or not timer.task_id:return available
    task=db.get(Task,timer.task_id)
    if not task:return available
    target=task_plan(db,user,task)
    current_remaining=max(0,timer.ends_at-now) if timer.running and timer.ends_at else timer.remaining
    rest=target['break_minutes']*60
    remaining=target['remaining_seconds']
    if timer.phase=='focus':
        elapsed=timer.elapsed+(max(0,now-timer.started_at) if timer.running and timer.started_at else 0)
        after_current=max(0,remaining-elapsed-current_remaining)
        seconds=current_remaining+rest+after_current+math.ceil(after_current/MAX_FOCUS_SECONDS)*rest
    else:
        seconds=(current_remaining if timer.phase=='break' else 0)+remaining+math.ceil(remaining/MAX_FOCUS_SECONDS)*rest
    return max(available,now+seconds)
