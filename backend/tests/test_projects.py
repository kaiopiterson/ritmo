from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo
import pytest
from sqlmodel import Session, SQLModel, create_engine, select
from app import ai, main
from app.models import Project, TaskProject, FocusProject, FocusLog, Timer, User, Task, SchemaMigration, Proposal
from app.migrations import migrate
from app.projects import project_state
from test_app import client, signup, task, propose, confirm


def project(c, name='Meu livro', **kwargs):
    response = c.post('/projects', json={'name': name, 'outcome': 'Primeiro rascunho pronto', 'starts_on': '2026-01-01', 'due_on': '2026-03-31', 'timezone': 'America/Sao_Paulo', **kwargs})
    assert response.status_code == 200, response.text
    return response.json()['id']


def state_project(c, identifier):
    return next(p for p in c.get('/state').json()['projects'] if p['id'] == identifier)


def link(c, item, identifier, previous=None):
    return c.put(f'/tasks/{item["id"]}/project', json={'project_id': identifier, 'expected_project_id': previous})


def test_project_validation_and_stale_edit(client):
    signup(client)
    assert client.post('/projects', json={'name': ' ', 'outcome': 'x', 'starts_on': '2026-01-01', 'due_on': '2026-03-31'}).status_code == 422
    assert client.post('/projects', json={'name': 'A', 'outcome': 'x', 'starts_on': '2026-02-01', 'due_on': '2026-01-01'}).status_code == 400
    identifier = project(client)
    payload = {'name': 'Livro revisado', 'outcome': 'Entregar original', 'starts_on': '2026-01-01', 'due_on': '2026-04-01', 'expected_version': 0}
    assert client.put(f'/projects/{identifier}', json=payload).status_code == 200
    assert client.put(f'/projects/{identifier}', json=payload).status_code == 409
    assert state_project(client, identifier)['name'] == 'Livro revisado'


def test_calendar_progress_is_not_delivery_progress(client):
    signup(client)
    identifier = project(client)
    with Session(main.engine) as db:
        user = db.exec(select(User)).one()
        timer = db.get(Timer, user.id)
        now = datetime(2026, 1, 24, 10, tzinfo=ZoneInfo('America/Sao_Paulo')).timestamp()
        projects, _ = project_state(db, user, timer, now)
        p = projects[0]
        assert p['id'] == identifier and p['day_number'] == 24
        assert p['total_days'] == 90 and p['days_remaining'] == 66
        assert p['elapsed_percent'] == 27 and p['delivery_percent'] is None
        assert p['focus_seconds'] == 0
        before = datetime(2025, 12, 30, 10, tzinfo=ZoneInfo('America/Sao_Paulo')).timestamp()
        p = project_state(db, user, timer, before)[0][0]
        assert p['day_number'] == 0 and p['elapsed_percent'] == 0 and p['starts_in_days'] == 2


def test_next_action_requires_own_pending_linked_task_and_version(client):
    signup(client)
    identifier = project(client)
    item = task(client)
    assert client.put(f'/projects/{identifier}/next-action', json={'task_id': item['id'], 'expected_version': 0}).status_code == 400
    assert link(client, item, identifier).status_code == 200
    assert client.put(f'/projects/{identifier}/next-action', json={'task_id': item['id'], 'expected_version': 0}).status_code == 409
    version = state_project(client, identifier)['version']
    assert client.put(f'/projects/{identifier}/next-action', json={'task_id': item['id'], 'expected_version': version}).status_code == 200
    state = client.get('/state').json()
    assert state['timer']['phase'] == 'idle'  # Choosing the action never starts it.
    assert state['projects'][0]['next_task_id'] == item['id']
    confirm(client, propose(client, item, 'complete'))
    assert state_project(client, identifier)['next_task_id'] is None
    assert state_project(client, identifier)['delivery_percent'] is None


def test_project_and_links_are_account_owned(client):
    signup(client)
    identifier = project(client, name='PRIVATE-PROJECT')
    item = task(client, 'PRIVATE-TASK')
    link(client, item, identifier)
    client.post('/auth/logout', json={})
    signup(client, 'other@example.com')
    own = task(client, 'Outra tarefa')
    state = client.get('/state')
    assert state.json()['projects'] == [] and state.json()['task_projects'] == []
    assert 'PRIVATE' not in state.text
    assert client.put(f'/projects/{identifier}/next-action', json={'task_id': own['id'], 'expected_version': 0}).status_code == 404
    assert link(client, own, identifier).status_code == 404
    assert link(client, item, project(client, 'Meu projeto')).status_code == 404
    assert 'PRIVATE-PROJECT' not in client.get('/assistant/context').text


def test_focus_attribution_survives_relink_and_history_is_not_backfilled(client,monkeypatch):
    signup(client)
    a = project(client, 'A')
    b = project(client, 'B')
    item = task(client)
    # Legacy/unassigned time stays unassigned when linked later.
    assert confirm(client, propose(client, item, 'start')).status_code == 200
    with Session(main.engine) as db:
        timer = db.exec(select(Timer)).one(); timer.started_at -= 25; timer.ends_at -= 25; db.add(timer); db.commit()
    timer = client.get('/state').json()['timer']
    client.post('/timer', json={'action': 'stop', 'version': timer['version']})
    assert link(client, item, a).status_code == 200
    assert state_project(client, a)['focus_seconds'] == 0
    from test_conversations import advance
    advance(monkeypatch,301)
    confirm(client, propose(client, item, 'start'))
    assert link(client, item, b, a).status_code == 409  # No moving an active session.
    with Session(main.engine) as db:
        timer = db.exec(select(Timer)).one(); timer.started_at -= 90; timer.ends_at -= 90; db.add(timer); db.commit()
    active = state_project(client, a)
    assert active['active_focus_seconds'] >= 90 and active['focus_seconds'] == 0
    timer = client.get('/state').json()['timer']
    client.post('/timer', json={'action': 'stop', 'version': timer['version']})
    recorded = state_project(client, a)['focus_seconds']
    assert 90 <= recorded < 100
    assert link(client, item, b, a).status_code == 200
    assert state_project(client, a)['focus_seconds'] == recorded
    assert state_project(client, b)['focus_seconds'] == 0
    assert link(client, item, None, a).status_code == 409  # Stale link from another device.
    confirm(client, propose(client, item, 'delete'))
    assert state_project(client, a)['focus_seconds'] == recorded
    assert state_project(client, b)['delivery_percent'] is None


def test_reopen_after_expiry_logs_only_block_once_and_no_new_focus(client):
    signup(client)
    identifier = project(client)
    item = task(client, minutes=1, break_minutes=5)
    link(client, item, identifier)
    confirm(client, propose(client, item, 'start'))
    with Session(main.engine) as db:
        timer = db.exec(select(Timer)).one()
        timer.started_at = main.time.time() - 86400
        timer.ends_at = timer.started_at + 60
        db.add(timer); db.commit()
    for _ in range(3):
        state = client.get('/state').json()
        assert state['timer']['phase'] == 'ready' and not state['timer']['running']
        assert len(state['logs']) == 1 and state['logs'][0]['seconds'] == 60
        assert state['projects'][0]['focus_seconds'] == 60
        assert state['projects'][0]['active_focus_seconds'] == 0


def test_assistant_cannot_create_proposal_even_with_malicious_provider(client, monkeypatch):
    signup(client)
    item = task(client)
    identifier = project(client)
    monkeypatch.setattr(ai.LocalProvider, 'respond', lambda *args: SimpleNamespace(reply='Sugestão de leitura.', action='complete', task_id=item['id'], delay_minutes=30))
    before = client.get('/state').json()
    response = client.post('/assistant', json={'message': 'Conclua e reorganize tudo'})
    assert response.status_code == 200 and response.json()['proposal'] is None
    after = client.get('/state').json()
    assert after['revision'] == before['revision']
    assert after['tasks'] == before['tasks'] and after['projects'] == before['projects']
    assert after['timer'] == before['timer']
    with Session(main.engine) as db:
        assert db.exec(select(Proposal)).all() == []
    # The explicit manual workflow still works once.
    proposal = propose(client, item, 'complete')
    assert confirm(client, proposal).status_code == 200
    assert confirm(client, proposal).status_code == 409


def test_project_context_has_read_only_mode_and_no_private_notes(client):
    signup(client)
    identifier = project(client)
    item = task(client, notes='PRIVATE-NOTES')
    link(client, item, identifier)
    response = client.get('/assistant/context')
    assert response.status_code == 200, response.text
    context = response.json()
    assert context['assistant_mode'] == 'registration_with_confirmation'
    assert context['projects'][0]['id'] == identifier
    assert context['projects'][0]['starts_on'] == '2026-01-01'
    assert context['tasks'][0]['project_id'] == identifier
    assert 'PRIVATE-NOTES' not in response.text


def test_additive_migration_preserves_legacy_rows_and_is_repeatable(tmp_path):
    engine = create_engine('sqlite:///' + str(tmp_path / 'legacy.db'))
    excluded = {'project', 'taskproject', 'focusproject', 'schemamigration', 'idea', 'milestone', 'projectentry', 'conversation', 'conversationturn', 'conversationaccess', 'conversationaccessevent', 'conversationaudioconsent', 'conversationaudioevent', 'conversationrecording', 'conversationaudioblock', 'conversationaudiogap', 'audiostoragequota', 'conversationtranscript', 'conversationtranscriptreview', 'accountterms', 'focusrecovery', 'pushsubscription', 'pushevent', 'projecttaskcreation', 'googleidentity', 'googleauthflow'}
    SQLModel.metadata.create_all(engine, tables=[table for table in SQLModel.metadata.sorted_tables if table.name not in excluded])
    with Session(engine) as db:
        db.add(User(id='legacy-user', email='legacy@example.com', name='Legacy', password='existing-hash'))
        db.add(Task(id='legacy-task', user_id='legacy-user', title='Preservar'))
        db.add(FocusLog(user_id='legacy-user', task_id='legacy-task', seconds=600, cycle_id='legacy-cycle'))
        db.commit()
    migrate(engine)
    migrate(engine)
    with Session(engine) as db:
        assert db.get(User, 'legacy-user').password == 'existing-hash'
        assert db.get(Task, 'legacy-task').title == 'Preservar'
        assert db.exec(select(FocusLog)).one().seconds == 600
        assert db.exec(select(Project)).all() == []
        assert len(db.exec(select(SchemaMigration)).all()) == 14
    engine.dispose()

