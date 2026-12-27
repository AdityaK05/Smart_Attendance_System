import os

# Configure isolated test environment BEFORE any app imports
os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-must-be-at-least-32-characters-long-123456")
os.environ.setdefault("COOKIE_SECURE", "false")
os.environ.setdefault("POSTGRES_DB", "smartattend_test")

# Default to SQLite in-memory/file ONLY when TEST_USE_POSTGRES is not set and PG isn't explicitly configured.
# In GitHub Actions CI (and Docker with pgvector), DATABASE_URL points to PostgreSQL with pgvector.
if not os.getenv("DATABASE_URL") and not os.getenv("TEST_USE_POSTGRES"):
    os.environ["DATABASE_URL"] = "sqlite:///./.pytest_smartattend.db"

import pytest
from sqlalchemy import event
from sqlalchemy.dialects.sqlite.base import SQLiteTypeCompiler

# Register pgvector SQLite compilation shim so full schema tests run cleanly without native pgvector DLL
if not hasattr(SQLiteTypeCompiler, "visit_VECTOR"):
    def _visit_vector(self, type_, **kw):
        return "JSON"
    SQLiteTypeCompiler.visit_VECTOR = _visit_vector

# Patch pgvector Vector bind/result processing on SQLite to store/load JSON float lists
import json

from pgvector.sqlalchemy import Vector

_orig_bind_processor = Vector.bind_processor
_orig_result_processor = Vector.result_processor


def _patched_bind_processor(self, dialect):
    if dialect.name == "sqlite":
        def process(value):
            if value is None:
                return None
            if hasattr(value, "tolist"):
                value = value.tolist()
            return json.dumps(list(value))
        return process
    return _orig_bind_processor(self, dialect)


def _patched_result_processor(self, dialect, coltype):
    if dialect.name == "sqlite":
        def process(value):
            if value is None:
                return None
            if isinstance(value, (list, tuple)):
                return list(value)
            return json.loads(value)
        return process
    return _orig_result_processor(self, dialect, coltype)


Vector.bind_processor = _patched_bind_processor
Vector.result_processor = _patched_result_processor

from app.core.database import SessionLocal, engine
from app.core.rate_limit import reset_all_limiters
from app.models import Base

if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


@pytest.fixture(scope="session")
def setup_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    if engine.dialect.name == "sqlite":
        Base.metadata.drop_all(bind=engine)
        engine.dispose()
        if os.path.exists(".pytest_smartattend.db"):
            try:
                os.remove(".pytest_smartattend.db")
            except OSError:
                pass


@pytest.fixture(autouse=True)
def _reset_rate_limiters():
    reset_all_limiters()
    yield
    reset_all_limiters()


@pytest.fixture(scope="function")
def db_session(setup_database):
    connection = engine.connect()
    transaction = connection.begin()
    session = SessionLocal(bind=connection)

    yield session

    session.close()
    transaction.rollback()
    connection.close()
