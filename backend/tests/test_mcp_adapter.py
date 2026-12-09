import pytest
from fastapi import HTTPException
from sqlmodel import Session, SQLModel, create_engine, select

from app import mcp_adapter
from app.models import Idea, Proposal, Routine, Task, User


@pytest.fixture
def db():
    engine = create_engine('sqlite://')
    SQLModel.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


def test_reads_are_limited_to_the_authenticated_account(db):
    ana = User(email='a@example.com', name='Ana', password='hash')
    other = User(email='b@example.com', name='Bia', password='hash')
    db.add_all([ana, other]); db.flush()
    db.add_all([Routine(user_id=ana.id, name='Minha'), Routine(user_id=other.id, name='Privada'),
                Idea(user_id=other.id, title='Ideia privada'), Task(user_id=other.id, title='Tarefa privada')])
    db.commit()
    assert [x['name'] for x in mcp_adapter.list_routines(db, ana)] == ['Minha']
    assert mcp_adapter.list_ideas(db, ana) == []
    assert mcp_adapter.list_tasks(db, ana) == []


def test_registration_requires_review_and_does_not_replace_pending(db):
    user = User(email='a@example.com', name='Ana', password='hash')
    db.add(user); db.commit()
    draft = {'routine_name': 'Estudar', 'activities': [{'title': 'Ler', 'minutes': 30}]}
    result = mcp_adapter.propose_registration(db, user, draft)
    assert db.exec(select(Routine)).all() == []
    assert db.exec(select(Task)).all() == []
    assert db.get(Proposal, result['id']).applied is False
    with pytest.raises(HTTPException) as error:
        mcp_adapter.propose_registration(db, user, draft)
    assert error.value.status_code == 409
    assert len(db.exec(select(Proposal)).all()) == 1
