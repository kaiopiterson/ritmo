"""Day planning rules shared by web and Android, with a controlled clock and the account time zone."""
import json
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
import pytest
from sqlmodel import Session, select
from app import main, planning, push
from app.models import PushSubscription, RoutineObservation, Task, TaskStep, User
from test_app import client, signup, task, propose, confirm  # noqa: F401

SP = ZoneInfo('America/Sao_Paulo')


def at(hour, minute=0, day=8):
    return datetime(2026, 12, day, hour, minute, tzinfo=SP).timestamp()


@pytest.fixture
def clock(monkeypatch):
    value = [at(13, 40)]
    monkeypatch.setattr(main.time, 'time', lambda: value[0])
    return value


def rid():
    return str(uuid.uuid4())


def state(c):
    response = c.get('/state')
    assert response.status_code == 200, response.text
    return response.json()


def edit(c, item, **values):
    body = {key: item[key] for key in ('title', 'notes', 'category_id', 'routine_id', 'minutes', 'break_minutes', 'priority', 'scheduled_at')}
    body.update(values)
    response = c.post(f'/tasks/{item["id"]}/edit-proposal', json=body)
    assert response.status_code == 200, response.text
    assert confirm(c, response.json()).status_code == 200


# ---------------------------------------------------------------- 1. window until the next commitment

def test_window_counts_down_to_the_next_fixed_commitment(client, clock):
    signup(client)
    assert state(client)['day_window'] is None  # Empty account: the line is hidden.
    task(client, 'Reunião passada', scheduled_at=at(11), fixed_time=True, minutes=30)
    meeting = task(client, 'Reunião', scheduled_at=at(14), fixed_time=True, minutes=30)
    window = state(client)['day_window']
    assert window['task_id'] == meeting['id'] and window['kind'] == 'fixed'
    assert window['window_minutes'] == 20 and window['limit_at'] == at(14) and not window['preparing']
    clock[0] = at(13, 40) + 30
    assert state(client)['day_window']['window_minutes'] == 19  # Rounded down, no seconds.
    clock[0] = at(14, 1)
    assert state(client)['day_window'] is None  # Started: nothing eligible left today.


def test_without_fixed_commitment_uses_next_scheduled_activity(client, clock):
    signup(client)
    item = task(client, 'Responder e-mails', scheduled_at=at(15), minutes=30)
    window = state(client)['day_window']
    assert window['task_id'] == item['id'] and window['kind'] == 'scheduled'


def test_events_tomorrow_do_not_show_today_and_day_rollover_shows_them(client, clock):
    signup(client)
    task(client, 'Dentista', scheduled_at=at(10, day=9), fixed_time=True, minutes=60)
    assert state(client)['day_window'] is None
    clock[0] = at(9, 0, day=9)
    assert state(client)['day_window']['window_minutes'] == 60


def test_overlapping_activity_shortens_the_window_without_changing_the_line(client, clock):
    signup(client)
    meeting = task(client, 'Reunião', scheduled_at=at(14), fixed_time=True, minutes=30)
    task(client, 'Ligação rápida', scheduled_at=at(13, 50), minutes=5)
    window = state(client)['day_window']
    assert window['task_id'] == meeting['id'] and window['limit_at'] == at(14)
    assert window['window_minutes'] == 10


def test_account_timezone_is_used_for_today(client, clock):
    signup(client)
    assert client.put('/assistant/profile', json={'timezone': 'Asia/Tokyo'}).status_code == 200
    # 13:40 in São Paulo is 01:40 of the next day in Tokyo; 23:00 São Paulo (11:00 Tokyo) is still "today" there.
    task(client, 'Chamada', scheduled_at=at(23), fixed_time=True, minutes=30)
    data = state(client)
    assert data['account_timezone'] == 'Asia/Tokyo' and data['account_today'] == '2026-12-09'
    assert data['day_window'] is not None


# ---------------------------------------------------------------- 2. choose by available time

def test_short_window_eligibility_uses_total_planned_duration(client, clock):
    signup(client)
    small = task(client, 'Arquivar recibos', minutes=8)
    task(client, 'Revisar contrato', minutes=25)
    task(client, 'Algo sem estimativa', minutes=5, duration_unknown=True)
    task(client, 'Consulta', minutes=5, fixed_time=True, scheduled_at=at(18))
    with Session(main.engine) as db:
        tasks = db.exec(select(Task)).all()
        assert [t.id for t in planning.short_eligible(tasks, 10)] == [small['id']]
        assert planning.short_eligible(tasks, 7) == []


# ---------------------------------------------------------------- 6. preparation

def test_preparation_starts_the_window_and_follows_reschedules(client, clock):
    signup(client)
    clock[0] = at(14, 5)
    consult = task(client, 'Consulta', scheduled_at=at(15), fixed_time=True, minutes=30, prep_minutes=35)
    window = state(client)['day_window']
    assert window['prep_starts_at'] == at(14, 25) and window['starts_at'] == at(15)
    assert window['window_minutes'] == 20 and not window['preparing']
    clock[0] = at(14, 30)
    window = state(client)['day_window']
    assert window['preparing'] and window['window_minutes'] == 0  # No task suggestions while preparing.
    clock[0] = at(14, 5)
    item = next(t for t in state(client)['tasks'] if t['id'] == consult['id'])
    edit(client, item, scheduled_at=at(16), prep_minutes=35, fixed_time=True)
    window = state(client)['day_window']
    assert window['prep_starts_at'] == at(15, 25) and window['starts_at'] == at(16)
    # Removing the preparation keeps the original time.
    item = next(t for t in state(client)['tasks'] if t['id'] == consult['id'])
    edit(client, item, prep_minutes=0)
    window = state(client)['day_window']
    assert window['prep_starts_at'] is None and window['starts_at'] == at(16)


def test_preparation_can_start_on_the_previous_day(client, clock):
    signup(client)
    clock[0] = at(20)
    task(client, 'Voo', scheduled_at=at(7, day=9), fixed_time=True, minutes=60, prep_minutes=600)
    window = state(client)['day_window']
    assert window['prep_starts_at'] == at(21) and window['window_minutes'] == 60


def test_older_clients_keep_new_fields_when_editing(client, clock):
    signup(client)
    item = task(client, 'Consulta', scheduled_at=at(15), fixed_time=True, minutes=30, prep_minutes=20, prep_reminder=True)
    edit(client, item, title='Consulta médica')  # Body without the new fields, like the current Android app.
    saved = next(t for t in state(client)['tasks'] if t['id'] == item['id'])
    assert saved['title'] == 'Consulta médica' and saved['prep_minutes'] == 20 and saved['fixed_time'] and saved['prep_reminder']
    legacy = task(client, 'Sem campos novos')
    assert legacy['prep_minutes'] is None and legacy['fixed_time'] is False and legacy['duration_unknown'] is False


def test_preparation_reminder_is_discreet_and_not_duplicated_after_edits(client, clock, monkeypatch):
    signup(client)
    monkeypatch.setattr(push, 'enabled', lambda: True)
    with Session(main.engine) as db:
        uid = db.exec(select(User)).one().id
        db.add(PushSubscription(user_id=uid, endpoint='https://fcm.googleapis.com/fcm/send/x', p256dh='k', auth='a'))
        db.commit()
    sent = []
    monkeypatch.setattr(push, '_send_to_user', lambda db, user_id, payload: sent.append(payload) or 1)
    clock[0] = at(14, 25)
    item = task(client, 'Consulta no Dr. Silva', scheduled_at=at(15), fixed_time=True, minutes=30, prep_minutes=35, prep_reminder=True)
    task(client, 'Sem lembrete', scheduled_at=at(16), fixed_time=True, minutes=30, prep_minutes=35)
    push.enqueue_task_reminders(main.engine, clock[0])
    # Edited before delivery: the queued reminder no longer matches and is dropped.
    clock[0] = at(14, 25) + 30
    item = next(t for t in state(client)['tasks'] if t['id'] == item['id'])
    edit(client, item, scheduled_at=at(15, 10), prep_minutes=45, prep_reminder=True, fixed_time=True)
    push.enqueue_task_reminders(main.engine, clock[0])
    push.send_pending(main.engine, clock[0])
    push.enqueue_task_reminders(main.engine, clock[0] + 15)
    push.send_pending(main.engine, clock[0] + 15)
    assert len(sent) == 1
    assert sent[0]['title'] == 'Hora de se preparar' and 'Silva' not in json.dumps(sent[0]) and 'Consulta' not in json.dumps(sent[0])


# ---------------------------------------------------------------- 3. tomorrow's first action

def test_tomorrow_intention_survives_resend_device_switch_and_day_rollover(client, clock):
    signup(client)
    report = task(client, 'Relatório mensal', minutes=60, scheduled_at=at(10, day=9))
    request_id = rid()
    body = {'request_id': request_id, 'day': '2026-12-09', 'task_id': report['id'], 'step_text': 'Abrir a planilha de outubro'}
    first = client.put('/day-intention', json=body)
    assert first.status_code == 200, first.text
    again = client.put('/day-intention', json=body)  # Lost response, resent.
    assert again.json()['replayed'] is True
    with Session(main.engine) as db:
        assert len(db.exec(select(TaskStep)).all()) == 1
    data = state(client)
    assert data['day_intentions']['tomorrow']['step_text'] == 'Abrir a planilha de outubro'
    assert data['day_intentions']['today'] is None
    clock[0] = at(8, 0, day=9)  # Next day, any device reading /state.
    data = state(client)
    today = data['day_intentions']['today']
    assert today['task_id'] == report['id'] and not today['acknowledged']
    saved = next(t for t in data['tasks'] if t['id'] == report['id'])
    assert saved['scheduled_at'] == at(10, day=9) and saved['minutes'] == 60  # Time and duration untouched.
    assert client.post('/day-intention/acknowledge', json={'day': '2026-12-09'}).status_code == 200
    assert state(client)['day_intentions']['today']['acknowledged'] is True
    clock[0] = at(8, 0, day=11)  # An old choice is simply not shown.
    assert state(client)['day_intentions']['today'] is None


def test_intention_for_a_removed_activity_is_neutral(client, clock):
    signup(client)
    item = task(client, 'Ligar para o banco')
    assert client.put('/day-intention', json={'request_id': rid(), 'day': '2026-12-09', 'task_id': item['id']}).status_code == 200
    assert confirm(client, propose(client, item, 'delete')).status_code == 200
    tomorrow = state(client)['day_intentions']['tomorrow']
    assert tomorrow['available'] is False and tomorrow['task_id'] is None


def test_intention_rejects_other_days_and_other_accounts(client, clock):
    signup(client)
    item = task(client, 'Minha atividade')
    assert client.put('/day-intention', json={'request_id': rid(), 'day': '2026-12-12', 'task_id': item['id']}).status_code == 400
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    assert client.put('/day-intention', json={'request_id': rid(), 'day': '2026-12-09', 'task_id': item['id']}).status_code == 404


# ---------------------------------------------------------------- 4. just try

def test_try_step_is_counted_once_on_resend(client, clock):
    signup(client)
    item = task(client, 'Declarar imposto', minutes=120)
    body = {'request_id': rid(), 'text': 'Abrir um recibo e localizar o valor', 'origin': 'try'}
    assert client.post(f'/tasks/{item["id"]}/steps', json=body).status_code == 200
    assert client.post(f'/tasks/{item["id"]}/steps', json=body).json()['replayed'] is True
    step = state(client)['task_steps'][0]
    assert client.put(f'/steps/{step["id"]}', json={'expected_version': step['version'], 'done': True}).status_code == 200
    data = state(client)
    assert next(t for t in data['tasks'] if t['id'] == item['id'])['status'] == 'pending'  # The activity is not finished.
    facts = client.get('/review').json()['facts']
    assert facts['steps_saved'] == 1 and facts['steps_done'] == 1


# ---------------------------------------------------------------- 7. next activity chosen in a transition

def test_next_choice_never_starts_the_timer_and_clears_when_started(client, clock):
    signup(client)
    first = task(client, 'Primeira', minutes=30)
    second = task(client, 'Segunda', minutes=30)
    assert confirm(client, propose(client, first, 'start')).status_code == 200
    clock[0] += 60  # Stopped within the false-start window: no recovery is imposed.
    timer = state(client)['timer']
    assert client.post('/timer', json={'action': 'stop', 'version': timer['version']}).status_code == 200
    assert client.put('/next-choice', json={'task_id': second['id']}).status_code == 200
    data = state(client)
    assert data['next_choice']['task_id'] == second['id'] and data['timer']['phase'] == 'idle'
    assert data['focus_recovery_until'] < clock[0]
    assert confirm(client, propose(client, second, 'start')).status_code == 200
    assert state(client)['next_choice'] is None


def test_next_choice_waits_for_recovery_after_a_real_block(client, clock):
    signup(client)
    first = task(client, 'Primeira', minutes=30)
    second = task(client, 'Segunda', minutes=30)
    assert confirm(client, propose(client, first, 'start')).status_code == 200
    clock[0] += 600
    timer = state(client)['timer']
    assert client.post('/timer', json={'action': 'stop', 'version': timer['version']}).status_code == 200
    assert client.put('/next-choice', json={'task_id': second['id']}).status_code == 200
    data = state(client)
    assert data['focus_recovery_until'] >= clock[0] + 5 * 60  # Recovery keeps its full duration.
    assert confirm(client, propose(client, second, 'start')).status_code == 409
    assert state(client)['next_choice']['task_id'] == second['id']
    assert client.delete('/next-choice').status_code == 200
    assert state(client)['next_choice'] is None


# ---------------------------------------------------------------- 8. capacity in Organizar dia

def plan(c, **body):
    response = c.post('/plan', json=body)
    assert response.status_code == 200, response.text
    return response.json()


def test_capacity_discounts_commitments_and_preparation_without_double_counting(client, clock):
    signup(client)
    clock[0] = at(12)
    meeting = task(client, 'Reunião', scheduled_at=at(12, 40), fixed_time=True, minutes=20, prep_minutes=10)
    # The call's preparation overlaps the meeting and its pause; the overlap is counted once.
    call = task(client, 'Chamada', scheduled_at=at(13, 5), fixed_time=True, minutes=10, prep_minutes=20)
    short = task(client, 'Curta', minutes=20, priority=1)
    long = task(client, 'Longa', minutes=30)
    task(client, 'Sem estimativa', minutes=30, duration_unknown=True)
    result = plan(client, end_at=at(14))
    capacity = result['capacity']
    # Busy 12:30–13:20: meeting preparation, meeting and pause, then the call (its preparation already inside).
    assert capacity['free_seconds'] == (30 + 40) * 60
    assert capacity['largest_gap_seconds'] == 40 * 60
    assert capacity['unknown_count'] == 1 and capacity['focus_seconds'] == 50 * 60 and capacity['fixed_count'] == 2
    placed = {i['task_id']: i for i in capacity['items']}
    assert placed[short['id']]['scheduled_at'] == at(12) and placed[short['id']]['fits']
    assert placed[long['id']]['scheduled_at'] == at(13, 20) and placed[long['id']]['fits']
    assert {c['task_id'] for c in result['changes']} == {short['id'], long['id']}  # Fixed ones never move.
    # Discarding the preview keeps the calendar.
    assert all(t['scheduled_at'] is None for t in state(client)['tasks'] if t['id'] in (short['id'], long['id']))
    assert meeting and call


def test_two_small_gaps_do_not_hold_one_longer_block(client, clock):
    signup(client)
    clock[0] = at(12)
    task(client, 'A', scheduled_at=at(12, 10), fixed_time=True, minutes=5)   # busy 12:10–12:20
    task(client, 'B', scheduled_at=at(12, 30), fixed_time=True, minutes=25)  # busy 12:30–13:00
    item = task(client, 'Vinte minutos', minutes=15)  # Reserves 20 min with its pause.
    capacity = plan(client, end_at=at(13))['capacity']
    assert capacity['free_seconds'] == 20 * 60 and capacity['largest_gap_seconds'] == 10 * 60
    assert capacity['items'][0]['task_id'] == item['id'] and capacity['items'][0]['fits'] is False
    assert capacity['overflow_count'] == 1


def test_remove_or_reduce_today_keeps_total_duration(client, clock):
    signup(client)
    clock[0] = at(12)
    big = task(client, 'Grande', minutes=120)
    other = task(client, 'Outra', minutes=30)
    result = plan(client, end_at=at(13), exclude_task_ids=[other['id']], today_minutes={big['id']: 40})
    item = result['capacity']['items'][0]
    assert len(result['capacity']['items']) == 1 and item['minutes_today'] == 40 and item['fits']
    assert confirm(client, result).status_code == 200
    data = {t['id']: t for t in state(client)['tasks']}
    assert data[big['id']]['minutes'] == 120 and data[big['id']]['scheduled_at'] == at(12)
    assert data[other['id']]['scheduled_at'] is None


def test_plan_without_new_fields_keeps_previous_behavior(client, clock):
    signup(client)
    clock[0] = at(12)
    first = task(client, 'Primeira', minutes=30, priority=1)
    second = task(client, 'Segunda', minutes=30)
    result = client.post('/plan', json={}).json()
    assert [c['task_id'] for c in result['changes']] == [first['id'], second['id']]
    assert result['changes'][1]['values']['scheduled_at'] == at(12, 35)


# ---------------------------------------------------------------- 9. tracked routines

def test_routine_duration_keeps_estimate_focus_and_reported_total_apart(client, clock):
    signup(client)
    routine = client.post('/routines', json={'name': 'Lavar a louça', 'track_duration': True}).json()
    item = task(client, 'Lavar a louça', minutes=20, routine_id=routine['id'])
    assert confirm(client, propose(client, item, 'start')).status_code == 200
    clock[0] += 12 * 60
    timer = state(client)['timer']
    assert client.post('/timer', json={'action': 'stop', 'version': timer['version']}).status_code == 200
    assert confirm(client, propose(client, item, 'complete')).status_code == 200
    for _ in range(2):  # Resent: still one observation.
        response = client.put(f'/tasks/{item["id"]}/duration', json={'minutes': 35})
        assert response.status_code == 200, response.text
    obs = response.json()['observation']
    assert obs['estimate_minutes'] == 20 and obs['focus_minutes'] == 12 and obs['reported_minutes'] == 35
    clock[0] += 86400
    later = task(client, 'Lavar a louça', minutes=30, routine_id=routine['id'])
    assert confirm(client, propose(client, later, 'complete')).status_code == 200  # Works without the timer.
    history = state(client)['routine_observations'][routine['id']]
    assert [h['estimate_minutes'] for h in history] == [30, 20]
    assert history[1]['reported_minutes'] == 35 and history[1]['focus_minutes'] == 12
    with Session(main.engine) as db:
        assert len(db.exec(select(RoutineObservation)).all()) == 2


def test_untracked_routines_and_legacy_edits(client, clock):
    signup(client)
    routine = client.post('/routines', json={'name': 'Academia'}).json()
    assert routine['track_duration'] is False
    item = task(client, 'Academia', minutes=60, routine_id=routine['id'])
    assert confirm(client, propose(client, item, 'complete')).status_code == 200
    assert client.put(f'/tasks/{item["id"]}/duration', json={'minutes': 50}).status_code == 409
    assert client.put(f'/routines/{routine["id"]}', json={'name': 'Academia', 'track_duration': True}).status_code == 200
    assert client.put(f'/routines/{routine["id"]}', json={'name': 'Academia', 'description': ''}).status_code == 200  # Older client.
    assert next(r for r in state(client)['routines'] if r['id'] == routine['id'])['track_duration'] is True
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    assert client.put(f'/tasks/{item["id"]}/duration', json={'minutes': 50}).status_code == 404
    with Session(main.engine) as db:
        assert db.exec(select(User)).all()
