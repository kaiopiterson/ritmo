"""Disposable PostgreSQL only: migration and concurrent retry of project creation."""
import os
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from uuid import uuid4

if os.getenv('RITMO_PROJECT_TASK_QA') != '1' or not os.getenv('DATABASE_URL', '').endswith('/ritmo_project_task_qa'):
    raise SystemExit('Use only the isolated project-task QA database.')

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlmodel import Session, select  # noqa: E402
from app import main  # noqa: E402
from app.migrations import migrate  # noqa: E402
from app.models import ProjectTaskCreation, SchemaMigration, Task  # noqa: E402

headers = {'X-Ritmo-Client': 'web', 'Origin': 'http://localhost:3210'}
with TestClient(main.app, headers=headers) as a:
    assert a.post('/auth/register', json={'email': f'{uuid4()}@example.invalid', 'password': str(uuid4()), 'name': 'QA projeto', 'accept_terms_version': 1}).status_code == 200
    assert a.post('/tasks', json={'title': 'Atividade anterior à migração'}).status_code == 200
    project = a.post('/projects', json={'name': 'QA livro', 'outcome': 'Rascunho pronto', 'starts_on': '2026-01-01', 'due_on': '2027-01-01'}).json()['id']
    # Recreate an 11-version database with existing data, then migrate twice.
    with main.engine.begin() as connection:
        connection.execute(text('DROP TABLE projecttaskcreation'))
        connection.execute(text('DELETE FROM schemamigration WHERE version = 12'))
    migrate(main.engine)
    migrate(main.engine)
    with Session(main.engine) as db:
        assert len(db.exec(select(Task)).all()) == 1
        assert len(db.exec(select(SchemaMigration)).all()) == 13
    body = {'title': 'Criar uma vez', 'request_id': str(uuid4()), 'expected_project_version': 0,
            'as_next_action': True, 'minutes': 120, 'break_minutes': 5}
    b = TestClient(main.app, headers=headers)
    b.cookies.update(a.cookies)
    barrier = Barrier(2)

    def create(client):
        barrier.wait(timeout=10)
        response = client.post(f'/projects/{project}/tasks', json=body)
        assert response.status_code == 200, response.text
        return response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(create, [a, b]))
    assert result[0]['id'] == result[1]['id']
    assert sorted(r['replayed'] for r in result) == [False, True]
    state = a.get('/state').json()
    assert len(state['tasks']) == 2 and len(state['task_projects']) == 1
    assert state['projects'][0]['version'] == 1
    assert not state['timer']['running'] and state['projects'][0]['delivery_percent'] is None
    with Session(main.engine) as db:
        assert len(db.exec(select(ProjectTaskCreation)).all()) == 1
    b.close()
print('PostgreSQL: migration 11 to 13 preserved existing data; concurrent retry saved one task, link and next action.')
