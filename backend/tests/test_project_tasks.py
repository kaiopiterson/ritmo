from uuid import uuid4

from sqlmodel import Session, select

from app import main
from app.models import ProjectTaskCreation
from test_app import client, signup, task, propose, confirm  # noqa: F401
from test_projects import project, state_project


def payload(**values):
    return {'title': 'Revisar primeiro capítulo', 'minutes': 120, 'break_minutes': 5,
            'request_id': str(uuid4()), 'expected_project_version': 0, **values}


def create(c, identifier, body):
    return c.post(f'/projects/{identifier}/tasks', json=body)


def test_create_link_and_optional_next_are_atomic_without_starting_focus(client):
    signup(client)
    identifier = project(client)
    response = create(client, identifier, payload(as_next_action=True))
    assert response.status_code == 200, response.text
    saved = client.get('/state').json()
    item = saved['tasks'][0]
    assert response.json()['id'] == item['id']
    assert saved['task_projects'] == [{'task_id': item['id'], 'project_id': identifier, 'user_id': item['user_id']}]
    p = state_project(client, identifier)
    assert p['next_task_id'] == item['id'] and p['version'] == 1
    assert p['focus_seconds'] == 0 and p['delivery_percent'] is None and p['entries'] == []
    assert item['focus_plan']['blocks'] == [30, 30, 30, 30]
    assert item['focus_plan']['reserved_minutes'] == 140
    assert saved['timer']['phase'] == 'idle' and not saved['timer']['running']


def test_new_activity_does_not_replace_next_action_without_choice(client):
    signup(client)
    identifier = project(client)
    original = create(client, identifier, payload(as_next_action=True)).json()['id']
    response = create(client, identifier, payload(expected_project_version=1))
    assert response.status_code == 200
    assert state_project(client, identifier)['next_task_id'] == original
    assert len(client.get('/state').json()['tasks']) == 2


def test_response_lost_retry_returns_same_activity_without_new_revision(client):
    signup(client)
    identifier = project(client)
    body = payload(as_next_action=True)
    first = create(client, identifier, body).json()
    before = client.get('/state').json()
    retry = create(client, identifier, body)
    assert retry.status_code == 200
    assert retry.json() == {'id': first['id'], 'replayed': True}
    after = client.get('/state').json()
    assert len(after['tasks']) == len(after['task_projects']) == 1
    assert after['revision'] == before['revision']
    assert state_project(client, identifier)['version'] == 1
    changed = create(client, identifier, {**body, 'title': 'Outro conteúdo'})
    assert changed.status_code == 409
    assert len(client.get('/state').json()['tasks']) == 1


def test_conflict_rolls_back_task_link_receipt_and_project_change(client):
    signup(client)
    identifier = project(client)
    existing = task(client, scheduled_at=1800000000)
    body = payload(scheduled_at=1800000000, as_next_action=True)
    assert create(client, identifier, body).status_code == 409
    state = client.get('/state').json()
    assert [t['id'] for t in state['tasks']] == [existing['id']]
    assert state['task_projects'] == []
    assert state_project(client, identifier)['version'] == 0
    assert state_project(client, identifier)['next_task_id'] is None
    with Session(main.engine) as db:
        assert db.exec(select(ProjectTaskCreation)).all() == []
    assert create(client, identifier, {**body, 'scheduled_at': None}).status_code == 200


def test_stale_project_does_not_create_partial_activity(client):
    signup(client)
    identifier = project(client)
    assert create(client, identifier, payload()).status_code == 200
    assert create(client, identifier, payload(as_next_action=True)).status_code == 409
    assert len(client.get('/state').json()['tasks']) == 1
    assert state_project(client, identifier)['next_task_id'] is None


def test_foreign_project_and_references_are_not_available(client):
    signup(client)
    foreign = project(client)
    category = client.post('/categories', json={'name': 'Privada'}).json()['id']
    routine = client.post('/routines', json={'name': 'Privada'}).json()['id']
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    own = project(client)
    assert create(client, foreign, payload()).status_code == 404
    assert create(client, own, payload(category_id=category)).status_code == 404
    assert create(client, own, payload(routine_id=routine)).status_code == 404
    assert client.get('/state').json()['tasks'] == []
    assert state_project(client, own)['version'] == 0


def test_request_identifier_is_scoped_to_account_and_reuse_for_another_project_conflicts(client):
    signup(client)
    first, second = project(client), project(client, name='Outro projeto')
    body = payload()
    original = create(client, first, body).json()['id']
    assert create(client, second, body).status_code == 409
    client.post('/auth/logout', json={})
    signup(client, 'bia@example.com')
    own = project(client)
    response = create(client, own, body)
    assert response.status_code == 200 and response.json()['id'] != original


def test_retry_does_not_resurrect_completed_activity_or_override_later_next_action(client):
    signup(client)
    identifier = project(client)
    body = payload(as_next_action=True)
    first = create(client, identifier, body).json()['id']
    assert confirm(client, propose(client, {'id': first}, 'complete')).status_code == 200
    current = state_project(client, identifier)
    other = create(client, identifier, payload(expected_project_version=current['version'], as_next_action=True)).json()['id']
    assert create(client, identifier, body).json() == {'id': first, 'replayed': True}
    state = client.get('/state').json()
    assert next(t for t in state['tasks'] if t['id'] == first)['status'] == 'done'
    assert state_project(client, identifier)['next_task_id'] == other


def test_invalid_request_and_focus_policy_do_not_write(client):
    signup(client)
    identifier = project(client)
    for body in [payload(request_id='invalid'), payload(title=' '), payload(break_minutes=4), payload(minutes=241)]:
        assert create(client, identifier, body).status_code == 422
    assert client.get('/state').json()['tasks'] == []
