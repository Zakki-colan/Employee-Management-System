from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

with patch.dict(
    "os.environ",
    {
        "DATABASE_URL": "sqlite://",
        "SECRET_KEY": "local-test-signing-key",
        "ALGORITHM": "HS256",
    },
):
    from app.databased import Base, get_db
    from app.main import app
    from app.models.leave_type import LeaveType


@pytest.fixture
def db_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")

    try:
        Base.metadata.create_all(engine)
        with Session(engine) as db:
            db.add(LeaveType(id=2, name="Casual Leave"))
            db.commit()
            yield db
    finally:
        engine.dispose()


@pytest.fixture
def client(db_session):
    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.fixture(autouse=True)
def mock_email_sending():
    targets = [
        "app.services.auth_service.send_email",
        "app.routers.leaves.send_email",
        "app.services.expense_service.send_email",
        "app.services.task_service.send_email",
        "app.services.project_service.send_email",
        "app.services.asset_service.send_email",
        "app.services.attendance_service.send_email",
    ]
    started_patches = [patch(target, return_value=True) for target in targets]
    for email_patch in started_patches:
        email_patch.start()
    try:
        yield
    finally:
        for email_patch in reversed(started_patches):
            email_patch.stop()
