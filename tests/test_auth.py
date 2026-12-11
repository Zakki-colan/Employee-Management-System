from datetime import date, datetime
from decimal import Decimal
from typing import Any, cast
from urllib.parse import parse_qs, urlparse
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.databased import Base, get_db
from app.main import app
from app.models.attendance import Attendance
from app.models.department import Department
from app.models.employee import Employee
from app.models.password_reset_token import PasswordResetToken
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import UserLogin, UserRegister
from app.services import auth_service, email_service, employee_service
from app.services.email_service import (
    EMAIL_IMAGE_CID,
    render_account_created_email,
    render_notification_email,
    render_password_reset_email,
)
from app.utils.security import (
    create_access_token,
    hash_password,
    hash_password_reset_token,
    hash_refresh_token,
    verify_password,
)


def test_new_account_email_includes_login_email_and_password(
    db_session, monkeypatch
):
    sent_emails = []
    monkeypatch.setattr(
        auth_service,
        "send_account_created_email",
        lambda *args, **kwargs: sent_emails.append((args, kwargs)),
    )
    data = UserRegister(
        username="New Employee",
        email="new-employee@example.com",
        password="admin-provided-password",
    )

    user = auth_service._create_user(data, "EMPLOYEE", db_session)

    assert len(sent_emails) == 1
    args, kwargs = sent_emails[0]
    assert not args
    assert kwargs["to_email"] == "new-employee@example.com"
    assert kwargs["username"] == "New Employee"
    assert kwargs["role"] == "EMPLOYEE"
    assert kwargs["password"] == "admin-provided-password"
    text_body, html_body = render_account_created_email(
        username=kwargs["username"],
        email=kwargs["to_email"],
        role=kwargs["role"],
        password=kwargs["password"],
    )
    assert "new-employee@example.com" in text_body
    assert "new-employee@example.com" in html_body
    assert "admin-provided-password" in text_body
    assert "admin-provided-password" in html_body
    assert ".email-container" in html_body
    assert "$username" not in html_body
    assert "align=\"center\"" in html_body
    assert "background-color:#123568" in html_body
    assert "Employee Management System" in html_body
    assert f"cid:{EMAIL_IMAGE_CID}" in html_body
    assert 'background-image:linear-gradient' in html_body
    assert "<img " not in html_body


def test_notification_email_uses_shared_html_template():
    html_body = render_notification_email(
        "Leave request approved",
        "Hello <Employee>,\nYour leave request was approved.",
    )

    assert "Leave request approved" in html_body
    assert "Hello &lt;Employee&gt;," in html_body
    assert "$subject" not in html_body
    assert "$body_html" not in html_body
    assert ".email-container" in html_body
    assert "align=\"center\"" in html_body
    assert "background-color:#123568" in html_body
    assert f"cid:{EMAIL_IMAGE_CID}" in html_body
    assert 'background-image:linear-gradient' in html_body
    assert "<img " not in html_body


def test_password_reset_email_uses_modern_ems_template():
    text_body, html_body = render_password_reset_email(
        username="Reset <User>",
        reset_url="https://ems.example.com/reset-password?token=a&b=c",
    )

    assert "Reset &lt;User&gt;" in html_body
    assert "https://ems.example.com/reset-password?token=a&amp;b=c" in html_body
    assert "Reset Password" in html_body
    assert "expires in 5 minutes" in html_body
    assert "Open this link to reset your password" in text_body
    assert f"cid:{EMAIL_IMAGE_CID}" in html_body
    assert 'background-image:linear-gradient' in html_body
    assert "<img " not in html_body


def test_email_message_embeds_corporate_headquarters_image(monkeypatch):
    sent_messages = []

    class FakeSMTP:
        def __init__(self, server, port, timeout):
            assert server == "smtp.example.com"
            assert port == 587
            assert timeout == 15

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc_value, traceback):
            return False

        def ehlo(self):
            return None

        def starttls(self):
            return None

        def login(self, username, password):
            assert username == "mailer@example.com"
            assert password == "secret"

        def send_message(self, message):
            sent_messages.append(message)

    monkeypatch.setenv("MAIL_USERNAME", "mailer@example.com")
    monkeypatch.setenv("MAIL_PASSWORD", "secret")
    monkeypatch.setenv("MAIL_FROM", "mailer@example.com")
    monkeypatch.setenv("MAIL_SERVER", "smtp.example.com")
    monkeypatch.setattr(email_service.smtplib, "SMTP", FakeSMTP)

    assert email_service.send_email(
        "employee@example.com",
        "EMS update",
        "Your update",
    )

    assert len(sent_messages) == 1
    message = sent_messages[0]
    image_parts = [
        part
        for part in message.walk()
        if part.get_content_type() == "image/jpeg"
    ]
    assert len(image_parts) == 1
    assert image_parts[0]["Content-ID"] == f"<{EMAIL_IMAGE_CID}>"
    assert image_parts[0]["Content-Disposition"] == (
        'inline; filename="ems-corporate-headquarters.jpg"'
    )
    assert any(
        b"cid:ems-corporate-headquarters" in part.get_payload(decode=True)
        for part in message.walk()
        if part.get_content_type() == "text/html"
    )


def test_password_reset_email_link_uses_frontend_and_token_only(
    client, db_session, monkeypatch
):
    user = User(
        username="reset-link-user",
        email="reset-link-user@example.com",
        hashed_password=hash_password("old-password"),
        role="EMPLOYEE",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()

    sent_emails = []
    monkeypatch.setattr(
        auth_service,
        "send_email",
        lambda *args, **kwargs: sent_emails.append((args, kwargs)) or True,
    )
    monkeypatch.setenv(
        "PASSWORD_RESET_URL",
        "https://ems.example.com/reset-password",
    )

    auth_service.request_password_reset(user.email, db_session)

    assert len(sent_emails) == 1
    args, kwargs = sent_emails[0]
    reset_url = parse_qs(
        urlparse(
            args[2]
            .split("Open this link to reset your password: ")[1]
            .splitlines()[0]
        ).query
    )
    assert set(reset_url) == {"token", "user_id"}
    assert len(reset_url["token"][0]) == 32
    assert reset_url["user_id"] == [str(user.id)]
    assert kwargs["html_body"]
    assert "https://ems.example.com/reset-password" in kwargs["html_body"]

    login = client.post(
        "/auth/login",
        json={"email": user.email, "password": "old-password"},
    )
    assert login.status_code == 200
    refresh_token = login.json()["data"]["refresh_token"]

    mismatched_user = client.post(
        "/auth/reset-password",
        json={
            "user_id": user.id + 1,
            "token": reset_url["token"][0],
            "password": "new-password",
        },
    )
    assert mismatched_user.status_code == 400
    assert (
        mismatched_user.json()["message"]
        == "Invalid or expired password reset token"
    )
    assert verify_password(
        "old-password",
        db_session.get(User, user.id).hashed_password,
    )

    reset = client.post(
        "/auth/reset-password",
        json={
            "user_id": user.id,
            "token": reset_url["token"][0],
            "password": "new-password",
        },
    )
    assert reset.status_code == 200
    assert verify_password("new-password", db_session.get(User, user.id).hashed_password)
    stored_reset_token = (
        db_session.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash
            == hash_password_reset_token(reset_url["token"][0])
        )
        .one()
    )
    assert stored_reset_token.used_at is not None

    reused = client.post(
        "/auth/reset-password",
        json={
            "user_id": user.id,
            "token": reset_url["token"][0],
            "password": "another-password",
        },
    )
    assert reused.status_code == 400
    assert reused.json()["message"] == "Password reset token has been used"
    assert client.post(
        "/auth/refresh",
        json={"refresh_token": refresh_token},
    ).status_code == 401
    assert (
        db_session.query(RefreshToken)
        .filter(RefreshToken.token_hash == hash_refresh_token(refresh_token))
        .one()
        .revoked_at
        is not None
    )


def test_forgot_password_keeps_generic_response_when_email_delivery_fails(
    client, db_session, monkeypatch, caplog
):
    user = User(
        username="reset-email-failure",
        email="reset-email-failure@example.com",
        hashed_password=hash_password("old-password"),
        role="EMPLOYEE",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()
    monkeypatch.setattr(auth_service, "send_email", lambda *args, **kwargs: False)

    response = client.post(
        "/auth/forgot-password",
        json={"email": user.email},
    )

    assert response.status_code == 200
    assert response.json()["message"] == (
        "If your account exists, a password reset email has been sent"
    )
    assert (
        f"Password reset email delivery failed for user_id={user.id}"
        in caplog.text
    )


def test_password_reset_rejects_invalid_token(
    client, db_session
):
    user = User(
        username="reset-mismatch-user",
        email="reset-mismatch-user@example.com",
        hashed_password=hash_password("old-password"),
        role="EMPLOYEE",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()

    response = client.post(
        "/auth/reset-password",
        json={
            "user_id": user.id,
            "token": "not-a-valid-password-reset-token",
            "password": "new-password",
        },
    )

    assert response.status_code == 400
    assert response.json()["message"] == "Invalid or expired password reset token"


def test_register_and_login_with_email():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine)
    with test_session() as session:
        admin = User(
            username="registration-admin",
            email="registration-admin@example.com",
            hashed_password="test-hash",
            role="ADMIN",
        )
        employee = User(
            username="registration-employee",
            email="registration-employee@example.com",
            hashed_password="test-hash",
            role="EMPLOYEE",
        )
        session.add_all([admin, employee])
        session.commit()
        admin_token = create_access_token({"sub": str(admin.id)})
        employee_token = create_access_token({"sub": str(employee.id)})

    def override_get_db():
        with test_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            registration_data = {
                "username": "Registration Check",
                "email": "registration-check@example.com",
                "password": "valid-test-password",
            }
            registration = client.post(
                "/auth/register",
                json=registration_data,
            )
            assert registration.status_code == 401

            registration = client.post(
                "/auth/register",
                json=registration_data,
                headers={"Authorization": f"Bearer {employee_token}"},
            )
            assert registration.status_code == 403

            registration = client.post(
                "/auth/register",
                json=registration_data,
                headers={"Authorization": f"Bearer {admin_token}"},
            )
            assert registration.status_code == 201

            login = client.post(
                "/auth/login",
                json={
                    "email": "registration-check@example.com",
                    "password": "valid-test-password",
                },
            )
            assert login.status_code == 200
            assert login.json()["data"]["token_type"] == "bearer"
    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_admin_can_login_with_email_or_username():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    test_session = sessionmaker(bind=engine)
    with test_session() as session:
        admin = User(
            username="login-admin",
            email="login-admin@example.com",
            hashed_password=hash_password("valid-test-password"),
            role="ADMIN",
        )
        session.add(admin)
        session.commit()

    def override_get_db():
        with test_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            for identifier in (
                "login-admin@example.com",
                "LOGIN-ADMIN@EXAMPLE.COM",
                "login-admin",
            ):
                response = client.post(
                    "/auth/login",
                    json={
                        "email": identifier,
                        "password": "valid-test-password",
                    },
                )
                assert response.status_code == 200
                assert response.json()["data"]["token_type"] == "bearer"

    finally:
        app.dependency_overrides.clear()
        engine.dispose()


def test_login_lockout_uses_configured_duration_and_generic_invalid_credentials(
    db_session, monkeypatch
):
    with pytest.raises(HTTPException) as missing_user_error:
        auth_service.login_user(
            UserLogin(email="missing@example.com", password="wrong-password"),
            db_session,
        )
    assert missing_user_error.value.status_code == 401
    assert missing_user_error.value.detail == "Invalid email or password"

    user = User(
        username="lockout-user",
        email="lockout-user@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
        is_active=True,
    )
    db_session.add(user)
    db_session.commit()

    monkeypatch.setattr(auth_service, "verify_password", lambda *_: False)
    credentials = UserLogin(
        email="lockout-user@example.com",
        password="wrong-password",
    )

    for _ in range(2):
        with pytest.raises(HTTPException) as error:
            auth_service.login_user(credentials, db_session)
        assert error.value.status_code == 401
        assert error.value.detail == "Invalid email or password"

    with pytest.raises(HTTPException) as error:
        auth_service.login_user(credentials, db_session)

    assert error.value.status_code == 423
    assert isinstance(error.value.detail, dict)
    lockout_detail = cast(dict[str, int], error.value.detail)
    assert lockout_detail["retry_after_seconds"] == 180
    assert lockout_detail["retry_after_minutes"] == 3
    assert db_session.get(User, user.id).failed_login_attempts == 3


def test_deactivate_employee_preserves_related_attendance():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)

    with session_factory() as db:
        user = User(
            username="delete-user",
            email="delete-user@example.com",
            hashed_password="hashed",
            role="EMPLOYEE",
            is_active=True,
        )
        department = Department(name="Engineering", description="Tech")
        db.add_all([user, department])
        db.commit()
        db.refresh(user)
        db.refresh(department)

        employee = Employee(
            full_name="Delete Me",
            phone="1234567890",
            hire_date=date(2024, 1, 1),
            position="Developer",
            salary=Decimal("50000.00"),
            department_id=department.id,
            user_id=user.id,
        )
        db.add(employee)
        db.commit()
        db.refresh(employee)

        attendance = Attendance(
            employee_id=employee.id,
            date=date(2026, 11, 13),
            check_in=datetime(2026, 11, 13, 9, 0),
            check_out=datetime(2026, 11, 13, 10, 0),
            status="PRESENT",
        )
        db.add(attendance)
        db.commit()

        response = employee_service.delete_employee(employee.id, db)

        assert response == {
            "employee_id": employee.id,
            "is_active": False,
        }
        persisted_employee = (
            db.query(Employee).filter(Employee.id == employee.id).first()
        )
        assert persisted_employee is not None
        assert persisted_employee.is_active is False
        assert (
            db.query(Attendance)
            .filter(Attendance.id == attendance.id)
            .first()
            is not None
        )

    engine.dispose()


def test_admin_cannot_assign_admin_role_during_registration():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)

    with session_factory() as db:
        admin_user = User(
            username="admin-role",
            email="admin-role@example.com",
            hashed_password="hashed",
            role="ADMIN",
            is_active=True,
        )
        db.add(admin_user)
        db.commit()
        db.refresh(admin_user)

        token = create_access_token({"sub": str(admin_user.id)})

        def override_get_db():
            with session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        try:
            with TestClient(app) as client:
                response = client.post(
                    "/auth/register",
                    json={
                        "username": "Should Not Be Created",
                        "email": "should-not-be-created@example.com",
                        "password": "demo-password",
                        "role": "ADMIN",
                    },
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert response.status_code == 403
                assert (
                    response.json()["message"]
                    == "Only a Super Admin can register a user with this role"
                )
                assert (
                    db.query(User)
                    .filter_by(email="should-not-be-created@example.com")
                    .first()
                    is None
                )
        finally:
            app.dependency_overrides.clear()

    engine.dispose()


def test_super_admin_can_register_employee_user():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session_factory = sessionmaker(bind=engine)

    with session_factory() as db:
        super_admin = User(
            username="super-admin-role",
            email="super-admin-role@example.com",
            hashed_password="hashed",
            role="SUPER_ADMIN",
            is_active=True,
        )
        db.add(super_admin)
        db.commit()
        db.refresh(super_admin)

        token = create_access_token({"sub": str(super_admin.id)})

        def override_get_db():
            with session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = override_get_db
        try:
            with TestClient(app) as client:
                response = client.post(
                    "/auth/register",
                    json={
                        "username": "New Admin User",
                        "email": "new-admin-user@example.com",
                        "password": "demo-password",
                    },
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert response.status_code == 201
                assert response.json()["data"]["role"] == "EMPLOYEE"
        finally:
            app.dependency_overrides.clear()

    engine.dispose()
