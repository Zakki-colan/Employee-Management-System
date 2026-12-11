from datetime import date, timedelta

from app.models.attendance import Attendance
from app.models.department import Department
from app.models.employee import Employee
from app.models.leave import Leave
from app.models.user import User
from app.services.attendance_service import local_now
from app.utils.security import create_access_token


def _authorization_header(user_id: int) -> dict[str, str]:
    token = create_access_token({"sub": str(user_id)})
    return {"Authorization": f"Bearer {token}"}


def test_employee_dashboard_returns_user_details_without_employee_profile(
    client, db_session
):
    user = User(
        username="unlinked-employee",
        email="unlinked-employee@example.com",
        hashed_password="must-not-be-returned",
        role="EMPLOYEE",
    )
    db_session.add(user)
    db_session.commit()

    response = client.get(
        "/dashboard/",
        headers=_authorization_header(user.id),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["user"] == {
        "id": user.id,
        "username": "unlinked-employee",
        "email": "unlinked-employee@example.com",
        "role": "EMPLOYEE",
        "is_active": True,
    }
    assert body["data"]["employee"] is None
    assert body["data"]["summary"] == {
        "total_attendance_records": 0,
        "total_leaves": 0,
        "pending_leaves": 0,
        "approved_leaves": 0,
    }
    assert body["data"]["today_attendance"] is None
    assert body["data"]["upcoming_leave"] is None
    assert "must-not-be-returned" not in response.text


def test_employee_dashboard_returns_full_linked_employee_profile(client, db_session):
    department = Department(
        id=3,
        name="Human Resources (HR)",
        description=(
            "Manages recruitment, employee onboarding, payroll coordination, "
            "employee records, and performance management."
        ),
    )
    user = User(
        id=40,
        username="Farha Jasmin",
        email="farha@example.com",
        hashed_password="must-not-be-returned",
        role="HR",
    )
    db_session.add_all([department, user])
    db_session.flush()

    employee = Employee(
        id=30,
        full_name="Farha Jasim",
        phone="9854732450",
        hire_date=date(2026, 6, 1),
        position="Senior",
        salary=120000,
        department_id=department.id,
        user_id=user.id,
    )
    db_session.add(employee)
    db_session.commit()
    upcoming_day = local_now().date() + timedelta(days=1)
    db_session.add(
        Leave(
            employee_id=employee.id,
            leave_type_id=2,
            start_date=upcoming_day,
            end_date=upcoming_day,
            leave_days=1,
            status="PENDING",
        )
    )
    db_session.commit()

    response = client.get(
        "/dashboard/",
        headers=_authorization_header(user.id),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["user"] == {
        "id": 40,
        "username": "Farha Jasmin",
        "email": "farha@example.com",
        "role": "HR",
        "is_active": True,
    }
    assert body["data"]["employee"] == {
        "id": 30,
        "full_name": "Farha Jasim",
        "phone_number": "9854732450",
        "hire_date": "2026-06-01",
        "position": "Senior",
        "salary": 120000,
        "department": {
            "id": 3,
            "name": "Human Resources (HR)",
            "description": (
                "Manages recruitment, employee onboarding, payroll "
                "coordination, employee records, and performance "
                "management."
            ),
        },
    }
    assert body["data"]["summary"] == {
        "total_attendance_records": 0,
        "total_leaves": 1,
        "pending_leaves": 1,
        "approved_leaves": 0,
    }
    assert body["data"]["today_attendance"] == {
        "employee_id": 30,
        "employee": {"id": 30, "name": "Farha Jasim"},
        "date": local_now().date().isoformat(),
        "sessions": [],
        "total_sessions": 0,
        "completed_sessions": 0,
        "ongoing_sessions": 0,
        "total_working_hours": "0h 00m",
        "total_working_minutes": 0,
        "attendance_status": "ABSENT",
    }
    assert body["data"]["upcoming_leave"] == {
        "id": 1,
        "leave_type": "Casual Leave",
        "start_date": upcoming_day.isoformat(),
        "end_date": upcoming_day.isoformat(),
        "leave_days": 1,
        "status": "PENDING",
    }
    assert "must-not-be-returned" not in response.text


def test_admin_dashboard_returns_project_summary(client, db_session):
    admin = User(
        username="dashboard-admin",
        email="dashboard-admin@example.com",
        hashed_password="must-not-be-returned",
        role="ADMIN",
    )
    db_session.add(admin)
    db_session.commit()

    response = client.get(
        "/dashboard/",
        headers=_authorization_header(admin.id),
    )

    assert response.status_code == 200
    assert response.json()["data"] == {
        "total_employees": 0,
        "active_employees": 0,
        "inactive_employees": 0,
        "total_departments": 0,
        "total_leaves": 0,
        "pending_leaves": 0,
        "approved_leaves": 0,
        "rejected_leaves": 0,
        "total_attendance_records": 0,
        "attendance_date": local_now().date().isoformat(),
        "today_attendance_records": 0,
        "employees_attended_today": 0,
        "ongoing_check_ins": 0,
    }


def test_admin_dashboard_includes_operational_counts(client, db_session):
    today = local_now()
    department = Department(name="Operations")
    admin = User(
        username="dashboard-operations-admin",
        email="dashboard-operations-admin@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    active_user = User(
        username="dashboard-active-employee",
        email="dashboard-active-employee@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    inactive_user = User(
        username="dashboard-inactive-employee",
        email="dashboard-inactive-employee@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    db_session.add_all([department, admin, active_user, inactive_user])
    db_session.flush()

    active_employee = Employee(
        full_name="Active Employee",
        phone="9876543001",
        hire_date=today.date(),
        position="Analyst",
        salary=50000,
        department_id=department.id,
        user_id=active_user.id,
    )
    inactive_employee = Employee(
        full_name="Inactive Employee",
        phone="9876543002",
        hire_date=today.date(),
        position="Analyst",
        salary=50000,
        department_id=department.id,
        user_id=inactive_user.id,
        is_active=False,
    )
    db_session.add_all([active_employee, inactive_employee])
    db_session.flush()
    db_session.add_all(
        [
            Attendance(
                employee_id=active_employee.id,
                date=today.date(),
                check_in=today,
            ),
            Attendance(
                employee_id=inactive_employee.id,
                date=today.date() - timedelta(days=1),
                check_in=today - timedelta(days=1),
            ),
            Leave(
                employee_id=active_employee.id,
                leave_type_id=2,
                start_date=today.date(),
                end_date=today.date(),
                leave_days=1,
                status="PENDING",
            ),
            Leave(
                employee_id=active_employee.id,
                leave_type_id=2,
                start_date=today.date(),
                end_date=today.date(),
                leave_days=1,
                status="ACCEPTED",
            ),
            Leave(
                employee_id=active_employee.id,
                leave_type_id=2,
                start_date=today.date(),
                end_date=today.date(),
                leave_days=1,
                status="REJECTED",
            ),
        ]
    )
    db_session.commit()

    response = client.get(
        "/dashboard/",
        headers=_authorization_header(admin.id),
    )

    assert response.status_code == 200
    data = response.json()["data"]
    assert data["active_employees"] == 1
    assert data["inactive_employees"] == 1
    assert data["today_attendance_records"] == 1
    assert data["employees_attended_today"] == 1
    assert data["ongoing_check_ins"] == 2
    assert data["pending_leaves"] == 1
    assert data["approved_leaves"] == 1
    assert data["rejected_leaves"] == 1
