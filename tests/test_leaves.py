from datetime import date, datetime, timedelta
from uuid import uuid4

from app.models import Department, Employee, Leave, User
from app.models.holiday import Holiday
from app.models.leave_balance import LeaveBalance
from app.models.leave_type import LeaveType
from app.routers import leaves as leave_router
from app.services import leave_service
from app.utils.security import create_access_token


def test_apply_leave(client, db_session, monkeypatch):
    monkeypatch.setattr(leave_service, "local_now", lambda: datetime(2026, 12, 9, 12))
    sent_emails = []
    monkeypatch.setattr(
        leave_router,
        "send_email",
        lambda *args: sent_emails.append(args),
    )
    unique = uuid4().hex
    user = User(
        username=f"leave-{unique}",
        email=f"leave-{unique}@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
        is_active=True,
    )
    department = Department(name=f"Leave Test {unique}")
    approver = User(
        username=f"approver-{unique}",
        email=f"approver-{unique}@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    db_session.add_all([user, department, approver])
    db_session.commit()

    employee = Employee(
        full_name="Leave Test Employee",
        phone="9876543210",
        hire_date=date(2026, 1, 1),
        position="Junior",
        salary=50000,
        department_id=department.id,
        user_id=user.id,
    )
    db_session.add(employee)
    db_session.commit()

    token = create_access_token({"sub": str(user.id)})
    try:
        leave_date = date.today() + timedelta(days=1)
        holidays = {day for (day,) in db_session.query(Holiday.holiday_date)}
        while leave_date.weekday() >= 5 or leave_date in holidays:
            leave_date += timedelta(days=1)

        response = client.post(
            "/leaves/",
            json={
                "leave_type_id": db_session.query(LeaveType.id)
                .filter_by(name="Casual Leave")
                .scalar(),
                "start_date": leave_date.isoformat(),
                "end_date": leave_date.isoformat(),
                "reason": "Personal work",
                "assigned_to_user_id": approver.id,
            },
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 201
        assert response.json()["data"]["employee_id"] == employee.id
        assert response.json()["data"]["status"] == "PENDING"
        assert sent_emails[0][0] == approver.email
        assert sent_emails[0][1] == "New leave request"

        review_response = client.patch(
            f"/leaves/{response.json()['data']['id']}/review",
            json={"status": "ACCEPTED"},
            headers={
                "Authorization": (
                    f"Bearer {create_access_token({'sub': str(approver.id)})}"
                )
            },
        )
        assert review_response.status_code == 200, review_response.text
        assert sent_emails[1][0] == user.email
        assert sent_emails[1][1] == "Leave request accepted"

        retrospective_leave = {
            "leave_type_id": db_session.query(LeaveType.id)
            .filter_by(name="Casual Leave")
            .scalar(),
            "start_date": "2026-12-07",
            "end_date": "2026-12-07",
            "reason": "Unexpected illness",
            "assigned_to_user_id": approver.id,
        }
        within_deadline = client.post(
            "/leaves/",
            json=retrospective_leave,
            headers={"Authorization": f"Bearer {token}"},
        )
        assert within_deadline.status_code == 201, within_deadline.text

        deadline_date = client.post(
            "/leaves/",
            json={
                **retrospective_leave,
                "start_date": "2026-11-19",
                "end_date": "2026-11-19",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert deadline_date.status_code == 201, deadline_date.text

        past_deadline = client.post(
            "/leaves/",
            json={
                **retrospective_leave,
                "start_date": "2026-11-18",
                "end_date": "2026-11-18",
            },
            headers={"Authorization": f"Bearer {token}"},
        )
        assert past_deadline.status_code == 400
        assert "within 20 days" in past_deadline.json()["message"]
    finally:
        db_session.rollback()
        db_session.query(Leave).filter(Leave.employee_id == employee.id).delete(
            synchronize_session=False
        )
        db_session.query(LeaveBalance).filter(
            LeaveBalance.employee_id == employee.id
        ).delete(synchronize_session=False)
        db_session.delete(employee)
        db_session.delete(user)
        db_session.delete(approver)
        db_session.delete(department)
        db_session.commit()


def test_pending_emergency_leave_reserves_balance_until_review(
    client, db_session, monkeypatch
):
    monkeypatch.setattr(leave_service, "local_now", lambda: datetime(2026, 12, 9, 12))
    unique = uuid4().hex
    employee_user = User(
        username=f"emergency-{unique}",
        email=f"emergency-{unique}@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
        is_active=True,
    )
    approver = User(
        username=f"emergency-approver-{unique}",
        email=f"emergency-approver-{unique}@example.com",
        hashed_password="test-hash",
        role="ADMIN",
        is_active=True,
    )
    department = Department(name=f"Emergency Leave Test {unique}")
    emergency_type = LeaveType(name="Emergency Leave")
    db_session.add_all(
        [employee_user, approver, department, emergency_type]
    )
    db_session.commit()

    employee = Employee(
        full_name="Emergency Leave Employee",
        phone="9876543211",
        hire_date=date(2026, 1, 1),
        position="Employee",
        salary=50000,
        department_id=department.id,
        user_id=employee_user.id,
    )
    db_session.add(employee)
    db_session.commit()

    employee_token = create_access_token({"sub": str(employee_user.id)})
    approver_token = create_access_token({"sub": str(approver.id)})
    employee_headers = {"Authorization": f"Bearer {employee_token}"}
    approver_headers = {"Authorization": f"Bearer {approver_token}"}

    first_application = {
        "leave_type_id": emergency_type.id,
        "start_date": "2026-12-10",
        "end_date": "2026-12-16",
        "reason": "Family emergency",
        "assigned_to_user_id": approver.id,
    }
    first = client.post(
        "/leaves/",
        json=first_application,
        headers=employee_headers,
    )
    assert first.status_code == 201, first.text

    balance = next(
        row
        for row in client.get(
            "/leaves/my-balance", headers=employee_headers
        ).json()["data"]
        if row["leave_type"] == "Emergency Leave"
    )
    assert balance["total_days"] == 8
    assert balance["pending_days"] == 5
    assert balance["remaining_days"] == 3

    second_application = {
        **first_application,
        "start_date": "2026-12-17",
        "end_date": "2026-12-23",
        "reason": "Another emergency",
    }
    second_while_pending = client.post(
        "/leaves/",
        json=second_application,
        headers=employee_headers,
    )
    assert second_while_pending.status_code == 400
    assert "Available days: 3" in second_while_pending.json()["message"]

    rejected = client.patch(
        f"/leaves/{first.json()['data']['id']}/review",
        json={"status": "REJECTED"},
        headers=approver_headers,
    )
    assert rejected.status_code == 200

    second_after_rejection = client.post(
        "/leaves/",
        json=second_application,
        headers=employee_headers,
    )
    assert second_after_rejection.status_code == 201, second_after_rejection.text
