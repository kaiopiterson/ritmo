"""Organizer flows: first steps, resume points and the weekly review (scenarios A–F)."""
import uuid
from datetime import datetime
from zoneinfo import ZoneInfo
import pytest
from sqlmodel import Session, select
from app import main
from app.models import Task, TaskInterruption, User
from app.migrations import migrate
from test_app import client, signup, task, propose, confirm  # noqa: F401

SP = ZoneInfo('America/Sao_Paulo')


@pytest.fixture
def clock(monkeypatch):
    value = [datetime(2026, 12, 8, 9, 0, tzinfo=SP).timestamp()]  # Tuesday morning in the account zone.
    monkeypatch.setattr(main.time, 'time', lambda: value[0])
    return value


def rid():
    return str(uuid.uuid4())


def interrupt(c, item, note='', request_id=None, pause=True):
    return c.post(f'/tasks/{item["id"]}/interruptions', json={'request_id': request_id or rid(), 'note': note, 'pause': pause})


def resume(c, interruption_id):
    return c.post(f'/interruptions/{interruption_id}/resume', json={})


def control(c, action):
    timer = c.get('/state').json()['timer']
    return c.post('/timer', json={'action': action, 'version': timer['version']})


def review(c, offset=0):
    response = c.get(f'/review?week_offset={offset}')
    assert response.status_code == 200, response.text
    return response.json()


def test_scenario_a_work_interrupted_resumes_on_the_right_activity_without_duplicates(client, clock):
    signup(client)
    work = task(client, 'Resolver a falha da pipeline', minutes=60)
    urgent = task(client, 'Atender demanda urgente')
    assert confirm(client, propose(client, work, 'start')).status_code == 200
    clock[0] += 600
    request_id = rid()
    note = 'Já conferi o build; falta comparar homologação'
    first = interrupt(client, work, note, request_id)
    assert first.status_code == 200 and first.json()['paused'] is True
    timer = client.get('/state').json()['timer']
    assert timer['phase'] == 'focus' and timer['running'] is False and timer['task_id'] == work['id']
    # The same request again (lost response, double tap) is the same episode and does not pause twice.
    again = interrupt(client, work, note, request_id)
    assert again.status_code == 200 and again.json()['replayed'] is True
    # Another demand becomes current; the note stays on the interrupted activity.
    assert control(client, 'stop').status_code == 200
    clock[0] += 3600
    assert confirm(client, propose(client, urgent, 'start')).status_code == 200
    state = client.get('/state').json()  # A reload or another device reads the same state.
    points = state['resume_points']
    assert len(points) == 1 and points[0]['task_id'] == work['id'] and points[0]['note'] == note and points[0]['open']
    assert resume(client, points[0]['id']).status_code == 200
    assert resume(client, points[0]['id']).status_code == 200  # Repeating "Retomar daqui" changes nothing.
    state = client.get('/state').json()
    assert state['timer']['task_id'] == urgent['id'] and state['timer']['running']  # Resuming never restarts a timer.
    assert state['resume_points'][0]['open'] is False and state['resume_points'][0]['note'] == note
    with Session(main.engine) as db:
        assert len(db.exec(select(TaskInterruption)).all()) == 1
    assert len([log for log in state['logs'] if log['task_id'] == work['id']]) == 1
    facts = review(client)['facts']
    assert facts['interruptions'] == 1 and facts['interruptions_resumed_same_day'] == 1


def test_resume_keeps_paused_timer_until_existing_confirmation(client, clock):
    signup(client)
    work = task(client, 'Comparar variáveis')
    confirm(client, propose(client, work, 'start'))
    clock[0] += 300
    item = interrupt(client, work, 'O build passou.').json()['interruption']
    clock[0] += 900
    result = resume(client, item['id']).json()
    assert result == {'task_id': work['id'], 'timer_paused': True}
    timer = client.get('/state').json()['timer']
    assert timer['running'] is False and timer['remaining'] == 1500
    assert control(client, 'resume').status_code == 200
    assert client.get('/state').json()['timer']['running'] is True


def test_urgent_pause_without_writing_and_interruption_without_timer(client, clock):
    signup(client)
    work = task(client, 'Responder e-mail')
    confirm(client, propose(client, work, 'start'))
    quick = interrupt(client, work)  # "Pausar sem escrever"
    assert quick.status_code == 200 and quick.json()['paused'] and quick.json()['interruption']['note'] == ''
    other = task(client, 'Arrumar a cozinha')
    no_timer = interrupt(client, other, 'Falta secar a louça')
    assert no_timer.status_code == 200 and no_timer.json()['paused'] is False


def test_scenario_b_family_routine_first_step_without_timer(client, clock):
    signup(client)
    morning = task(client, 'Preparar a manhã')
    response = client.post(f'/tasks/{morning["id"]}/steps', json={'request_id': rid(), 'text': '  Separar   a mochila ', 'origin': 'too_big'})
    assert response.status_code == 200
    step = response.json()['step']
    assert step['text'] == 'Separar a mochila' and step['done'] is False
    done = client.put(f'/steps/{step["id"]}', json={'expected_version': step['version'], 'done': True})
    assert done.status_code == 200 and done.json()['step']['done'] is True
    assert client.put(f'/steps/{step["id"]}', json={'expected_version': step['version'], 'done': True}).status_code == 409
    state = client.get('/state').json()
    assert state['tasks'][0]['status'] == 'pending'  # The activity stays open until an explicit conclusion.
    assert state['timer']['phase'] == 'idle' and state['logs'] == []
    assert state['task_steps'][0]['done'] is True
    confirm(client, propose(client, morning, 'complete'))
    assert client.get('/state').json()['tasks'][0]['status'] == 'done'


def test_scenario_c_low_energy_worry_is_kept_without_task_or_timer(client, clock):
    signup(client)
    current = task(client, 'Planilha do mês')
    response = client.post('/ideas', json={'request_id': rid(), 'title': 'Ligar para o dentista', 'description': ''})
    assert response.status_code == 200
    state = client.get('/state').json()
    assert [t['id'] for t in state['tasks']] == [current['id']]
    assert state['ideas'][0]['title'] == 'Ligar para o dentista' and state['ideas'][0]['status'] == 'saved'
    assert state['timer']['phase'] == 'idle'


def test_scenario_d_retry_after_network_failure_counts_once_and_keeps_latest_text(client, clock):
    signup(client)
    work = task(client, 'Deploy de homologação')
    request_id = rid()
    assert interrupt(client, work, 'Falta comparar', request_id).status_code == 200
    retried = interrupt(client, work, 'Falta comparar as variáveis', request_id)
    assert retried.status_code == 200 and retried.json()['interruption']['note'] == 'Falta comparar as variáveis'
    assert review(client)['facts']['interruptions'] == 1
    other = task(client, 'Outra atividade')
    assert interrupt(client, other, 'x', request_id).status_code == 409


def test_scenario_e_review_counts_match_definitions_in_account_timezone(client, clock):
    signup(client)
    work = task(client, 'Relatório')
    quiet = task(client, 'Preparar a manhã')
    # Two interruptions on the same activity on Tuesday.
    first = interrupt(client, work, 'parte 1').json()['interruption']
    clock[0] += 3600
    resume(client, first['id'])
    clock[0] += 3600
    second = interrupt(client, work, 'parte 2').json()['interruption']
    # 23:30 local time is still the same day in São Paulo, although it is already Wednesday in UTC.
    clock[0] = datetime(2026, 12, 8, 23, 30, tzinfo=SP).timestamp()
    third = interrupt(client, quiet, 'mochila').json()['interruption']
    resume(client, third['id'])
    # Next day: the second episode is resumed on another day.
    clock[0] = datetime(2026, 12, 9, 8, 0, tzinfo=SP).timestamp()
    resume(client, second['id'])
    # Activity without timer: a first step saved and done.
    step = client.post(f'/tasks/{quiet["id"]}/steps', json={'request_id': rid(), 'text': 'Separar a mochila'}).json()['step']
    client.put(f'/steps/{step["id"]}', json={'expected_version': 0, 'done': True})
    data = review(client)
    assert data['week_start'] == '2026-12-07' and data['timezone'] == 'America/Sao_Paulo'
    facts = data['facts']
    assert facts['interruptions'] == 3
    assert facts['interruptions_resumed_same_day'] == 2 and facts['interruptions_resumed_later'] == 1
    assert facts['interruptions_open'] == 0
    assert facts['interrupted_activities'] == 2 and facts['activities_resumed_same_day'] == 2
    assert facts['steps_saved'] == 1 and facts['steps_done'] == 1
    assert facts['focus_seconds'] == 0 and facts['completed_activities'] == 0
    # A week without records is neutral and empty.
    empty = review(client, -1)
    assert empty['has_records'] is False and not any(empty['facts'].values())
    assert client.get('/review?week_offset=1').status_code == 400


def test_weekly_practice_is_optional_and_previous_answer_returns(client, clock):
    signup(client)
    data = review(client)
    assert data['practice'] == {'skill': None, 'repeat_note': '', 'version': 0} and data['previous_repeat'] is None
    week = data['week_start']
    saved = client.put('/review/practice', json={'week_start': week, 'skill': 'start', 'repeat_note': 'Deixar escrito o próximo comando', 'expected_version': 0})
    assert saved.status_code == 200
    assert client.put('/review/practice', json={'week_start': week, 'skill': None, 'repeat_note': '', 'expected_version': 0}).status_code == 409
    assert client.put('/review/practice', json={'week_start': '2026-12-08', 'expected_version': 0}).status_code == 400
    assert client.put('/review/practice', json={'week_start': '2026-12-14', 'expected_version': 0}).status_code == 400
    clock[0] += 6 * 86400  # Next Monday, within the login session.
    following = review(client)
    assert following['practice']['skill'] is None
    assert following['previous_repeat'] == {'week_start': week, 'repeat_note': 'Deixar escrito o próximo comando'}


def test_scenario_f_activity_created_before_update_uses_full_flow(client, clock):
    signup(client)
    with Session(main.engine) as db:
        user = db.exec(select(User)).one()
        legacy = Task(user_id=user.id, title='Atividade antiga', minutes=60, break_minutes=3)
        db.add(legacy)
        db.commit()
        legacy_id = legacy.id
    migrate(main.engine)  # Repeating the migration preserves existing content.
    item = {'id': legacy_id}
    assert client.post(f'/tasks/{legacy_id}/steps', json={'request_id': rid(), 'text': 'Abrir o arquivo'}).status_code == 200
    confirm(client, propose(client, item, 'start'))
    point = interrupt(client, item, 'Voltar pela seção 2').json()
    assert point['paused']
    resume(client, point['interruption']['id'])
    assert control(client, 'resume').status_code == 200
    clock[0] += 1800
    state = client.get('/state').json()
    assert state['timer']['phase'] == 'break' and state['timer']['remaining'] == 300  # Existing minimum break rule.
    assert state['tasks'][0]['break_minutes'] == 3  # Legacy value not rewritten.
    clock[0] += 300
    assert client.get('/state').json()['timer']['phase'] == 'ready'
    confirm(client, propose(client, item, 'complete'))
    state = client.get('/state').json()
    assert state['tasks'][0]['status'] == 'done' and state['resume_points'] == [] and state['task_steps'] == []


def test_organizer_data_is_account_owned_and_out_of_ai_context(client, clock):
    signup(client)
    work = task(client, 'Privada')
    secret = 'PRIVATE-RESUME-NOTE'
    point = interrupt(client, work, secret).json()['interruption']
    step = client.post(f'/tasks/{work["id"]}/steps', json={'request_id': rid(), 'text': 'PRIVATE-STEP'}).json()['step']
    context = client.get('/assistant/context?surface=overview')
    assert context.status_code == 200 and secret not in context.text and 'PRIVATE-STEP' not in context.text
    client.post('/auth/logout', json={})
    signup(client, 'other@example.com')
    assert resume(client, point['id']).status_code == 404
    assert client.put(f'/steps/{step["id"]}', json={'expected_version': 0, 'done': True}).status_code == 404
    assert interrupt(client, work, 'x').status_code == 404
    assert client.post(f'/tasks/{work["id"]}/steps', json={'request_id': rid(), 'text': 'x'}).status_code == 404
    state = client.get('/state').json()
    assert state['resume_points'] == [] and state['task_steps'] == [] and review(client)['has_records'] is False


def test_validation_limits(client, clock):
    signup(client)
    work = task(client, 'Limites')
    assert client.post(f'/tasks/{work["id"]}/steps', json={'request_id': rid(), 'text': '   '}).status_code == 422
    assert client.post(f'/tasks/{work["id"]}/steps', json={'request_id': rid(), 'text': 'x' * 201}).status_code == 422
    assert interrupt(client, work, 'x' * 501).status_code == 422
    assert client.put('/review/practice', json={'week_start': '2026-12-07', 'skill': 'humor', 'expected_version': 0}).status_code == 422
