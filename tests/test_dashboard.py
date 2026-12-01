from datetime import date

from app.models.department import Department
from app.models.employee import Employee
from app.models.user import User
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

    response = client.get(
        "/dashboard/",
        headers=_authorization_header(user.id),
    )

    assert response.status_code == 200
    body = response.json()
    assert body == {
        "success": True,
        "message": "Employee dashboard data retrieved successfully",
        "status_code": 200,
        "data": {
            "user": {
                "id": 40,
                "username": "Farha Jasmin",
                "email": "farha@example.com",
                "role": "HR",
                "is_active": True,
            },
            "employee": {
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
            },
            "summary": {
                "total_attendance_records": 0,
                "total_leaves": 0,
                "pending_leaves": 0,
                "approved_leaves": 0,
            },
        },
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
        "total_departments": 0,
        "total_leaves": 0,
        "pending_leaves": 0,
        "total_attendance_records": 0,
    }
