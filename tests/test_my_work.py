from datetime import date

from app.models import Department, Employee, Project, Task, User
from app.utils.security import create_access_token


def _create_user(db_session, username: str, role: str) -> User:
    user = User(
        username=username,
        email=f"{username}@example.com",
        hashed_password="test-hash",
        role=role,
    )
    db_session.add(user)
    db_session.flush()
    return user


def _create_employee(db_session, user: User, department: Department, index: int):
    employee = Employee(
        full_name=f"Employee {index}",
        phone=f"98765432{index:02d}",
        hire_date=date(2026, 1, 1),
        position="Junior",
        salary=50000,
        department_id=department.id,
        user_id=user.id,
    )
    db_session.add(employee)
    db_session.flush()
    return employee


def _authorization_header(user: User) -> dict[str, str]:
    token = create_access_token({"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


def test_employee_can_get_only_their_projects_and_tasks(client, db_session):
    admin = _create_user(db_session, "my-work-admin", "ADMIN")
    employee_user = _create_user(db_session, "my-work-employee", "EMPLOYEE")
    other_user = _create_user(db_session, "other-work-employee", "EMPLOYEE")
    department = Department(name="My Work Engineering")
    db_session.add(department)
    db_session.flush()
    employee = _create_employee(db_session, employee_user, department, 1)
    other_employee = _create_employee(db_session, other_user, department, 2)

    my_project = Project(
        project_name="My Project",
        start_date=date(2026, 1, 1),
        deadline=date(2026, 12, 31),
        created_by=admin.id,
        employees=[employee],
    )
    other_project = Project(
        project_name="Other Project",
        start_date=date(2026, 1, 1),
        deadline=date(2026, 12, 31),
        created_by=admin.id,
        employees=[other_employee],
    )
    db_session.add_all([my_project, other_project])
    db_session.flush()
    db_session.add_all(
        [
            Task(
                task_name="My Task",
                project_id=my_project.id,
                assigned_to=employee.id,
                due_date=date(2026, 12, 15),
                priority="HIGH",
                status="TODO",
                created_by=admin.id,
            ),
            Task(
                task_name="Other Task",
                project_id=other_project.id,
                assigned_to=other_employee.id,
                due_date=date(2026, 12, 15),
                priority="HIGH",
                status="TODO",
                created_by=admin.id,
            ),
        ]
    )
    db_session.commit()
    headers = _authorization_header(employee_user)

    projects_response = client.get("/projects/my", headers=headers)
    tasks_response = client.get("/tasks/my", headers=headers)

    assert projects_response.status_code == 200, projects_response.text
    assert [
        project["id"] for project in projects_response.json()["data"]["items"]
    ] == [
        my_project.id
    ]
    assert tasks_response.status_code == 200, tasks_response.text
    assert [
        task["task_name"] for task in tasks_response.json()["data"]["items"]
    ] == [
        "My Task"
    ]
    assert tasks_response.json()["data"]["items"][0]["assigned_to"] == {
        "id": employee.id,
        "name": employee.full_name,
    }
    assert tasks_response.json()["data"]["items"][0]["project"] == {
        "id": my_project.id,
        "name": my_project.project_name,
    }
    assert tasks_response.json()["data"]["items"][0]["priority"] == {
        "id": 3,
        "name": "HIGH",
    }
    assert tasks_response.json()["data"]["items"][0]["status"] == {
        "id": 1,
        "name": "TODO",
    }

    task_response = client.get(
        f"/tasks/{tasks_response.json()['data']['items'][0]['id']}",
        headers=headers,
    )
    assert task_response.status_code == 200, task_response.text
    assert task_response.json()["data"]["assigned_to"] == {
        "id": employee.id,
        "name": employee.full_name,
    }


def test_employee_can_only_update_status_of_assigned_task(client, db_session):
    admin = _create_user(db_session, "task-status-admin", "ADMIN")
    employee_user = _create_user(db_session, "task-status-employee", "EMPLOYEE")
    other_user = _create_user(db_session, "task-status-other", "EMPLOYEE")
    department = Department(name="Task Status Engineering")
    db_session.add(department)
    db_session.flush()
    employee = _create_employee(db_session, employee_user, department, 3)
    other_employee = _create_employee(db_session, other_user, department, 4)
    project = Project(
        project_name="Status Project",
        start_date=date(2026, 1, 1),
        deadline=date(2026, 12, 31),
        created_by=admin.id,
        employees=[employee, other_employee],
    )
    db_session.add(project)
    db_session.flush()
    my_task = Task(
        task_name="Status My Task",
        project_id=project.id,
        assigned_to=employee.id,
        due_date=date(2026, 12, 15),
        priority="HIGH",
        status="TODO",
        created_by=admin.id,
    )
    other_task = Task(
        task_name="Status Other Task",
        project_id=project.id,
        assigned_to=other_employee.id,
        due_date=date(2026, 12, 15),
        priority="MEDIUM",
        status="TODO",
        created_by=admin.id,
    )
    db_session.add_all([my_task, other_task])
    db_session.commit()
    headers = _authorization_header(employee_user)

    own_response = client.patch(
        f"/tasks/{my_task.id}/status",
        headers=headers,
        json={"status": "IN_PROGRESS"},
    )
    other_response = client.patch(
        f"/tasks/{other_task.id}/status",
        headers=headers,
        json={"status": "COMPLETED"},
    )
    invalid_response = client.patch(
        f"/tasks/{my_task.id}/status",
        headers=headers,
        json={"status": "TODA"},
    )

    assert own_response.status_code == 200, own_response.text
    assert own_response.json()["data"]["status"] == {
        "id": 2,
        "name": "IN_PROGRESS",
    }
    assert other_response.status_code == 403
    assert invalid_response.status_code == 400

    on_hold_response = client.patch(
        f"/tasks/{my_task.id}/status",
        headers=headers,
        json={"status": "ON_HOLD"},
    )
    assert on_hold_response.status_code == 200, on_hold_response.text
    assert on_hold_response.json()["data"]["status"] == {
        "id": 4,
        "name": "ON_HOLD",
    }
