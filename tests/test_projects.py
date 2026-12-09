from datetime import date

from app.models import Department, Employee, Project, Task, User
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
        {
            "id": first_employee.id,
            "full_name": first_employee.full_name,
            "status": "PLANNED",
        },
        {
            "id": second_employee.id,
            "full_name": second_employee.full_name,
            "status": "PLANNED",
        },
    ]

    project_detail = client.get(
        f"/projects/{project.id}",
        headers=headers,
    )
    project_list = client.get("/projects/", headers=headers)
    expected_employees = [
        {
            "id": first_employee.id,
            "full_name": first_employee.full_name,
            "status": "PLANNED",
        },
        {
            "id": second_employee.id,
            "full_name": second_employee.full_name,
            "status": "PLANNED",
        },
    ]
    assert project_detail.status_code == 200, project_detail.text
    assert project_detail.json()["data"]["employees"] == expected_employees
    assert project_list.status_code == 200, project_list.text
    listed_project = next(
        item
        for item in project_list.json()["data"]["items"]
        if item["id"] == project.id
    )
    assert listed_project["employees"] == expected_employees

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


def test_admin_can_list_projects_without_employee_assignments(client, db_session):
    admin = User(
        username="project-list-admin",
        email="project-list-admin@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    db_session.add(admin)
    db_session.flush()
    project = Project(
        project_name="Employee Portal",
        description="Build the employee portal",
        start_date=date(2026, 1, 1),
        deadline=date(2026, 12, 31),
        created_by=admin.id,
    )
    db_session.add(project)
    db_session.commit()

    response = client.get("/projects/", headers=_authorization_header(admin))

    assert response.status_code == 200, response.text
    assert response.json()["data"]["items"][0]["employees"] == []


def test_my_projects_summarizes_each_employees_task_status(client, db_session):
    admin = User(
        username="project-status-summary-admin",
        email="project-status-summary-admin@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    department = Department(name="Project Status Summary")
    db_session.add_all([admin, department])
    db_session.flush()
    employees = [
        _create_employee(db_session, department, index)
        for index in range(10, 15)
    ]
    project = Project(
        project_name="Status Summary Project",
        start_date=date(2026, 1, 1),
        deadline=date(2026, 12, 31),
        created_by=admin.id,
        employees=employees,
    )
    db_session.add(project)
    db_session.flush()

    task_statuses = [
        ["COMPLETED"],
        ["IN_PROGRESS", "TODO"],
        ["ON_HOLD", "IN_PROGRESS"],
        ["COMPLETED", "TODO"],
        [],
    ]
    for employee, statuses in zip(employees, task_statuses):
        for index, task_status in enumerate(statuses):
            db_session.add(
                Task(
                    task_name=f"Task {employee.id}-{index}",
                    project_id=project.id,
                    assigned_to=employee.id,
                    due_date=date(2026, 12, 15),
                    priority="MEDIUM",
                    status=task_status,
                    created_by=admin.id,
                )
            )
    db_session.commit()

    response = client.get(
        "/projects/my",
        headers=_authorization_header(employees[0].user),
    )

    assert response.status_code == 200, response.text
    result = response.json()["data"]["items"][0]["employees"]
    assert [employee["status"] for employee in result] == [
        "COMPLETED",
        "IN_PROGRESS",
        "ON_HOLD",
        "PLANNED",
        "PLANNED",
    ]


def test_assigned_employee_can_update_project_status(client, db_session):
    admin = User(
        username="project-status-admin",
        email="project-status-admin@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    department = Department(name="Project Status Engineering")
    db_session.add_all([admin, department])
    db_session.flush()
    employee = _create_employee(db_session, department, 5)
    other_employee = _create_employee(db_session, department, 6)
    project = Project(
        project_name="Status Project",
        start_date=date(2026, 1, 1),
        deadline=date(2026, 12, 31),
        created_by=admin.id,
        employees=[employee],
    )
    db_session.add(project)
    db_session.commit()

    response = client.patch(
        f"/projects/{project.id}/status",
        headers=_authorization_header(employee.user),
        json={"status": "in_progress"},
    )
    unauthorized_response = client.patch(
        f"/projects/{project.id}/status",
        headers=_authorization_header(other_employee.user),
        json={"status": "COMPLETED"},
    )
    invalid_status_response = client.patch(
        f"/projects/{project.id}/status",
        headers=_authorization_header(employee.user),
        json={"status": "UNKNOWN"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "IN_PROGRESS"
    assert unauthorized_response.status_code == 403
    assert invalid_status_response.status_code == 400
    assert db_session.get(Project, project.id).status == "IN_PROGRESS"
