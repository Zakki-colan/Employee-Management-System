from datetime import date, datetime, timezone
from decimal import Decimal

from app.models import (
    Asset,
    Attendance,
    Department,
    Employee,
    Leave,
    Project,
    Task,
    User,
)
from app.models.expense import Expense
from app.utils.security import create_access_token


def _authorization_header(user: User) -> dict[str, str]:
    token = create_access_token({"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


def test_paginated_module_lists_serialize_orm_items(client, db_session):
    admin = User(
        username="pagination-admin",
        email="pagination-admin@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    employee_user = User(
        username="pagination-employee",
        email="pagination-employee@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    department = Department(name="Pagination Department")
    db_session.add_all([admin, employee_user, department])
    db_session.flush()

    employee = Employee(
        full_name="Pagination Employee",
        phone="9876543210",
        hire_date=date(2026, 1, 1),
        position="Junior",
        salary=Decimal("50000"),
        user_id=employee_user.id,
        department_id=department.id,
    )
    project = Project(
        project_name="Pagination Project",
        start_date=date(2026, 1, 1),
        deadline=date(2026, 12, 31),
        created_by=admin.id,
    )
    db_session.add_all([employee, project])
    db_session.flush()
    asset = Asset(
        asset_name="Pagination Asset",
        asset_type="MOBILE",
        serial_number="PAG-ASSET-001",
        purchase_date=date(2026, 1, 1),
        purchase_price=Decimal("1000.00"),
        description="Pagination test asset",
        status="ASSIGNED",
        employee_id=employee.id,
    )
    db_session.add_all(
        [
            asset,
            Attendance(
                employee_id=employee.id,
                date=date(2026, 1, 2),
                check_in=datetime(2026, 1, 2, 9, tzinfo=timezone.utc),
                status="PRESENT",
            ),
            Task(
                task_name="Pagination Task",
                project_id=project.id,
                assigned_to=employee.id,
                due_date=date(2026, 12, 1),
                priority="MEDIUM",
                status="TODO",
                created_by=admin.id,
            ),
            Leave(
                employee_id=employee.id,
                leave_type_id=2,
                start_date=date(2026, 12, 1),
                end_date=date(2026, 12, 1),
                leave_days=1,
                reason="Pagination test",
                status="PENDING",
                assigned_to_user_id=admin.id,
            ),
            Expense(
                employee_id=employee.id,
                category="TRAVEL",
                amount=Decimal("100.00"),
                currency="INR",
                expense_date=date(2026, 12, 1),
                description="Pagination test",
                status="PENDING",
                assigned_to_user_id=admin.id,
            ),
        ]
    )
    db_session.commit()

    headers = _authorization_header(admin)
    endpoints = (
        (
            "/assets/",
            "employee",
            {"id": employee.id, "name": employee.full_name},
        ),
        (
            "/attendance/",
            "employee",
            {"id": employee.id, "name": employee.full_name},
        ),
        ("/projects/", "project_name", "Pagination Project"),
        ("/tasks/", "task_name", "Pagination Task"),
        ("/leaves/", "reason", "Pagination test"),
        ("/expenses/", "description", "Pagination test"),
    )
    for endpoint, field, expected in endpoints:
        response = client.get(
            endpoint,
            headers=headers,
            params={"page": 1, "page_size": 10},
        )
        assert response.status_code == 200, response.text
        data = response.json()["data"]
        assert data["total"] == 1
        assert len(data["items"]) == 1
        assert data["items"][0][field] == expected
        if endpoint == "/tasks/":
            assert data["items"][0]["assigned_to"] == {
                "id": employee.id,
                "name": employee.full_name,
            }

    asset_response = client.get(
        f"/assets/{asset.id}",
        headers=headers,
    )
    assert asset_response.status_code == 200, asset_response.text
    assert asset_response.json()["data"]["employee"] == {
        "id": employee.id,
        "name": employee.full_name,
    }

    expense_response = client.get(
        "/expenses/",
        headers=headers,
        params={"page": 1, "page_size": 10},
    )
    assert expense_response.status_code == 200, expense_response.text
    expense_item = expense_response.json()["data"]["items"][0]
    assert expense_item["employee_id"] == employee.id
    assert expense_item["employee_name"] == "Pagination Employee"


def test_attendance_check_in_returns_attendance_item(client, db_session):
    user = User(
        username="check-in-employee",
        email="check-in-employee@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    department = Department(name="Attendance Department")
    db_session.add_all([user, department])
    db_session.flush()
    employee = Employee(
        full_name="Check In Employee",
        phone="9876543211",
        hire_date=date(2026, 1, 1),
        position="Junior",
        salary=Decimal("50000"),
        user_id=user.id,
        department_id=department.id,
    )
    db_session.add(employee)
    db_session.commit()

    response = client.post(
        "/attendance/check-in",
        headers=_authorization_header(user),
    )

    assert response.status_code == 201, response.text
    data = response.json()["data"]
    assert data["employee"] == {"id": employee.id, "name": employee.full_name}
    assert data["status"] == "PRESENT"
