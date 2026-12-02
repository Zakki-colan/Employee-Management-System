from datetime import date

from app.models import Department, Employee, Project, User
from app.schemas.employee import EmployeePosition
from app.utils.security import create_access_token


def _authorization_header(user: User) -> dict[str, str]:
    token = create_access_token({"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


def _create_employee(db_session, department: Department, index: int) -> Employee:
    user = User(
        username=f"project-employee-{index}",
        email=f"project-employee-{index}@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    db_session.add(user)
    db_session.flush()
    employee = Employee(
        full_name=f"Project Employee {index}",
        phone=f"98765432{index:02d}",
        hire_date=date(2026, 1, 1),
        position=EmployeePosition.JUNIOR.value,
        salary=50000,
        department_id=department.id,
        user_id=user.id,
    )
    db_session.add(employee)
    db_session.flush()
    return employee


def test_admin_can_assign_and_unassign_project_employees(client, db_session):
    admin = User(
        username="project-admin",
        email="project-admin@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    department = Department(name="Project Engineering")
    db_session.add_all([admin, department])
    db_session.flush()
    first_employee = _create_employee(db_session, department, 1)
    second_employee = _create_employee(db_session, department, 2)
    project = Project(
        project_name="Employee Portal",
        description="Build the employee portal",
        start_date=date(2026, 1, 1),
        deadline=date(2026, 12, 31),
        created_by=admin.id,
    )
    db_session.add(project)
    db_session.commit()

    headers = _authorization_header(admin)
    response = client.put(
        f"/projects/{project.id}/employees",
        headers=headers,
        json={"employee_ids": [first_employee.id, second_employee.id]},
    )

    assert response.status_code == 200
    assigned = response.json()["data"]["employees"]
    assert assigned == [
        {"id": first_employee.id, "full_name": first_employee.full_name},
        {"id": second_employee.id, "full_name": second_employee.full_name},
    ]

    invalid_assignment = client.put(
        f"/projects/{project.id}/employees",
        headers=headers,
        json={"employee_ids": [first_employee.id, 99999]},
    )
    assert invalid_assignment.status_code == 404
    assigned_employees = db_session.get(Project, project.id).employees
    assert [employee.id for employee in assigned_employees] == [
        first_employee.id,
        second_employee.id,
    ]

    unassigned = client.put(
        f"/projects/{project.id}/employees",
        headers=headers,
        json={"employee_ids": []},
    )
    assert unassigned.status_code == 200
    assert unassigned.json()["data"]["employees"] == []
