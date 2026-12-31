import os

# These must be set before the app is imported.
os.environ["SECRET_KEY"] = "a-test-key-that-is-long-enough-for-jwt"
os.environ["ORGANIZER_CODE"] = "test-code"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client(tmp_path):
    """A fresh, empty database for every test. Your real one is never touched."""
    engine = create_engine(f"sqlite:///{tmp_path}/test.db")
    Base.metadata.create_all(engine)
    TestSession = sessionmaker(bind=engine)

    def test_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = test_db
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()