"""Account-scoped project summaries; calendar progress is never delivery progress."""
from datetime import datetime
from zoneinfo import ZoneInfo
from sqlmodel import select
from .models import Project, Task, TaskProject, FocusLog, FocusProject, Milestone, ProjectEntry


def delivery_progress(milestones):
    included = [item for item in milestones if not item.archived]
    done = sum(item.done for item in included)
    return {'milestones_total': len(included), 'milestones_done': done,
            'delivery_percent': int(100 * done / len(included) + 0.5) if included else None}


def project_state(db, user, timer, now):
    projects = db.exec(select(Project).where(Project.user_id == user.id).order_by(Project.created_at.desc())).all()
    links = db.exec(select(TaskProject).where(TaskProject.user_id == user.id)).all()
    tasks = {task.id: task for task in db.exec(select(Task).where(Task.user_id == user.id)).all()}
    bindings = {link.task_id: link.project_id for link in links}
    milestones = db.exec(select(Milestone).where(Milestone.user_id == user.id).order_by(Milestone.created_at, Milestone.id)).all()
    totals = {}
    for log, snapshot in db.exec(select(FocusLog, FocusProject).join(FocusProject, FocusLog.cycle_id == FocusProject.cycle_id).where(FocusLog.user_id == user.id, FocusProject.user_id == user.id)).all():
        totals[snapshot.project_id] = totals.get(snapshot.project_id, 0) + log.seconds
    current = db.get(FocusProject, timer.cycle_id)
    active = 0
    if timer.phase == 'focus':
        active = timer.elapsed + (max(0, min(now, timer.ends_at or now) - (timer.started_at or now)) if timer.running else 0)
    result = []
    for project in projects:
        today = datetime.fromtimestamp(now, ZoneInfo(project.timezone)).date()
        total = (project.due_on - project.starts_on).days + 1
        day = max(0, (today - project.starts_on).days + 1)
        next_task = tasks.get(project.next_task_id)
        next_id = next_task.id if next_task and next_task.status == 'pending' and bindings.get(next_task.id) == project.id else None
        result.append({**project.model_dump(), 'next_task_id': next_id,
            'total_days': total, 'day_number': day,
            'days_remaining': max(0, (project.due_on - today).days),
            'starts_in_days': max(0, (project.starts_on - today).days),
            'overdue_days': max(0, (today - project.due_on).days),
            'elapsed_percent': round(min(100, 100 * day / total)),
            'focus_seconds': totals.get(project.id, 0),
            'active_focus_seconds': int(active) if current and current.user_id == user.id and current.project_id == project.id else 0,
            **delivery_progress([item for item in milestones if item.project_id == project.id]),
            'milestones': [item.model_dump() for item in milestones if item.project_id == project.id],
            'entries': [item.model_dump() for item in db.exec(select(ProjectEntry).where(ProjectEntry.user_id == user.id, ProjectEntry.project_id == project.id).order_by(ProjectEntry.created_at.desc(), ProjectEntry.id.desc()).limit(20)).all()],
        })
    return result, [link.model_dump() for link in links]
