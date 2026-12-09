from fastapi import HTTPException
import sqlalchemy.orm
from app.models.employee import Employee
from app.models.project import Project
from app.schemas.project import ProjectAssignment, ProjectCreate, ProjectUpdate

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
        .order_by(Project.id)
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
        .order_by(Project.id)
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