from fastapi import HTTPException
import sqlalchemy.orm
from app.models.employee import Employee
from app.models.project import Project
from app.models.task import Task
from app.schemas.project import ProjectAssignment, ProjectCreate, ProjectUpdate
from app.services.email_service import send_email


def serialize_projects(projects: list[Project], db: sqlalchemy.orm.Session):
    if not projects:
        return []

    project_ids = [project.id for project in projects]
    task_statuses: dict[tuple[int, int], list[str]] = {}
    task_rows = (
        db.query(Task.project_id, Task.assigned_to, Task.status)
        .filter(
            Task.project_id.in_(project_ids),
            Task.assigned_to.is_not(None),
        )
        .all()
    )
    for project_id, employee_id, task_status in task_rows:
        if employee_id is None:
            continue
        task_statuses.setdefault((project_id, employee_id), []).append(
            task_status.strip().upper()
        )

    return [
        {
            "id": project.id,
            "project_name": project.project_name,
            "description": project.description,
            "start_date": project.start_date,
            "deadline": project.deadline,
            "created_by": project.created_by,
            "employees": [
                {
                    "id": employee.id,
                    "full_name": employee.full_name,
                    "status": _summarize_task_statuses(
                        task_statuses.get((project.id, employee.id), [])
                    ),
                }
                for employee in project.employees
            ],
        }
        for project in projects
    ]


def _summarize_task_statuses(statuses: list[str]) -> str:
    if "ON_HOLD" in statuses:
        return "ON_HOLD"
    if "IN_PROGRESS" in statuses:
        return "IN_PROGRESS"
    if statuses and all(status == "COMPLETED" for status in statuses):
        return "COMPLETED"
    return "PLANNED"


def create_project(data: ProjectCreate, admin_id: int, db: sqlalchemy.orm.Session):
    
    project = Project(
        project_name=data.project_name,
        description=data.description,
        start_date=data.start_date,
        deadline=data.deadline,
        created_by=admin_id
    )
    
    try:
        db.add(project)
        db.commit()
        db.refresh(project)
    except Exception:
        db.rollback()
        raise
    return project

def get_all_project(db: sqlalchemy.orm.Session, page: int = 1, page_size: int = 15):
    projects = (
        db.query(Project)
        .order_by(Project.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    
    return projects

def get_my_projects(employee_id: int, db: sqlalchemy.orm.Session):
    
    return (
        db.query(Project)
        .join(Project.employees)
        .filter(Employee.id == employee_id)
        .order_by(Project.id.desc())
        .all()
    )
def get_project_by_id(project_id:int, db: sqlalchemy.orm.Session):
    
    project = db.query(Project).filter(
        Project.id == project_id
    ).first()
    
    if not project:
        raise HTTPException( status_code=404, detail=" Your Project Not Found!")
    
    return project


def assign_project_employees(
    project_id: int,
    data: ProjectAssignment,
    db: sqlalchemy.orm.Session,
):
    project = get_project_by_id(project_id, db)
    employees_by_id = {
        employee.id: employee
        for employee in db.query(Employee)
        .filter(Employee.id.in_(data.employee_ids))
        .all()
    }
    missing_ids = sorted(set(data.employee_ids) - employees_by_id.keys())
    if missing_ids:
        raise HTTPException(
            status_code=404,
            detail=f"Employees not found: {', '.join(map(str, missing_ids))}",
        )

    project.employees = [
        employees_by_id[employee_id] for employee_id in data.employee_ids
    ]
    try:
        db.commit()
        db.refresh(project)
    except Exception:
        db.rollback()
        raise

    for employee in project.employees:
        send_email(
            employee.user.email,
            f"Project Assignment Notification: {project.project_name}",
            (
                f"Hello {employee.full_name},\n\n"
                f"You have been assigned to the project "
                f"{project.project_name}.\n"
                f"Deadline: {project.deadline}"
            ),
        )
    return project


def update_project(project_id: int, data:ProjectUpdate, db: sqlalchemy.orm.Session):
    project = get_project_by_id(project_id, db)
    
    project.project_name = data.project_name
    project.description = data.description
    project.start_date = data.start_date
    project.deadline = data.deadline
    
    try:
        db.commit()
        db.refresh(project)
        
    except Exception:
        db.rollback()
        raise
    return project


def update_project_status(
    project_id: int,
    status: str,
    employee_id: int,
    db: sqlalchemy.orm.Session,
):
    project = get_project_by_id(project_id, db)
    if all(employee.id != employee_id for employee in project.employees):
        raise HTTPException(
            status_code=403,
            detail="You can only update the status of projects assigned to you",
        )

    project.status = status
    try:
        db.commit()
        db.refresh(project)
    except Exception:
        db.rollback()
        raise
    return project


def delete_project(project_id: int, db:sqlalchemy.orm.Session):
    
    project = get_project_by_id(project_id, db)
    
    try:
        db.delete(project)
        db.commit()
    except Exception:
        db.rollback()
        raise
    return {"message": "You'r Project Deleted Successfully"}