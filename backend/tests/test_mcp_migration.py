from sqlalchemy import inspect
from sqlmodel import Session, create_engine, select

from app.migrations import migrate
from app.models import SchemaMigration, User


def test_mcp_migration_is_additive_and_repeatable():
    engine = create_engine('sqlite://')
    migrate(engine)
    with Session(engine) as db:
        user = User(email='ana@example.com', name='Ana', password='hash')
        db.add(user)
        db.commit()
        user_id = user.id
    migrate(engine)
    with Session(engine) as db:
        assert db.get(User, user_id).name == 'Ana'
        assert db.exec(select(SchemaMigration).where(SchemaMigration.version == 16)).first()
    assert {'mcptoken', 'mcprefreshtoken', 'mcpauthorizationcode', 'mcpconsent', 'mcpclient'} <= set(inspect(engine).get_table_names())
    engine.dispose()
