from fastapi import HTTPException
from sqlalchemy.orm import Session, selectinload
from app.models.task import Task
from app.models.project import Project
from app.models.employee import Employee
from app.schemas.task import TaskCreate, TaskUpdate
from app.services.email_service import send_email

def check_project(project_id: int, db: Session):
    project = db.query(Project).filter(Project.id == project_id).first()
    
    if not project:
        raise HTTPException(status_code=404, detail="You'r Project Not Found")
    
    return project

def check_employee(employee_id: int | None , db:Session):
    if employee_id is None: 
        return
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
    if not employee:
            raise HTTPException(status_code=404, detail= "Employee is Not Found")
        
        
def check_duplicate_assignment(
    data: TaskCreate | TaskUpdate,
    db: Session,
    *,
    exclude_task_id: int | None = None,
) -> None:
    if data.assigned_to is None:
        return

    query = db.query(Task.id).filter(
        Task.project_id == data.project_id,
        Task.assigned_to == data.assigned_to,
        Task.task_name == data.task_name,
        Task.description == data.description,
        Task.due_date == data.due_date,
        Task.priority == data.priority,
    )
    if exclude_task_id is not None:
        query = query.filter(Task.id != exclude_task_id)

    if query.first():
        raise HTTPException(
            status_code=409,
            detail="This task is already assigned to this employee in the project",
        )


def create_task(data: TaskCreate, admin_id: int, db:Session):
    check_project(data.project_id, db)
    check_employee(data.assigned_to, db)
    check_duplicate_assignment(data, db)
    
    task = Task(
        task_name= data.task_name,
        description= data.description,
        project_id= data.project_id,
        assigned_to= data.assigned_to,
        due_date= data.due_date,
        priority=data.priority,
        created_by= admin_id
    )
    try:
        db.add(task)
        db.commit()
        db.refresh(task)
        
    except Exception:
        db.rollback()
        raise

    if task.assigned_to:
        employee = db.get(Employee, task.assigned_to)
        if employee:
            send_email(
                employee.user.email,
                "New task assigned",
                (
                    f"Hello {employee.full_name},\n\n"
                    f"A new task has been assigned to you: {task.task_name}.\n"
                    f"Due date: {task.due_date}\n"
                    f"Priority: {task.priority}"
                ),
            )
    
    return task

def get_all_tasks(db:Session, page: int = 1, page_size: int = 15):
    tasks = (
        db.query(Task)
        .options(
            selectinload(Task.project),
            selectinload(Task.assigned_employee),
        )
        .order_by(Task.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    
    return tasks

def get_my_tasks(employee_id: int, db: Session):
        return (
            db.query(Task)
            .options(
                selectinload(Task.project),
                selectinload(Task.assigned_employee),
            )
            .filter(Task.assigned_to == employee_id)
            .order_by(Task.id.desc())
            .all()
        )


def get_task_by_id(task_id: int, db:Session):
    task = (
        db.query(Task)
        .options(
            selectinload(Task.project),
            selectinload(Task.assigned_employee),
        )
        .filter(Task.id == task_id)
        .first()
    )
    
    if not task:
        raise HTTPException(status_code=404, detail="You'r Task Not Found")
    
    return task

def update_task(task_id: int, data: TaskUpdate, db:Session):
    
    task = get_task_by_id(task_id, db)
    
    check_project(data.project_id, db)
    check_employee(data.assigned_to, db)
    check_duplicate_assignment(data, db, exclude_task_id=task_id)
    
    task.task_name = data.task_name
    task.description = data.description
    task.project_id = data.project_id
    task.assigned_to = data.assigned_to
    task.due_date = data.due_date
    task.priority = data.priority
    
    try:
        db.commit()
        db.refresh(task)
        
    except Exception:
        db.rollback()
        raise
    
    return task

def update_task_status(
    task_id: int,
    new_status: str,
    db: Session,
    employee_id: int | None = None,
):
    task = get_task_by_id(task_id, db)
    
    if employee_id is not None and task.assigned_to != employee_id:
        raise HTTPException(
            status_code=403,
            detail="You can only update status for tasks assigned to you",
        )
    
    task.status = new_status
    
    try:
        db.commit()
        db.refresh(task)
        
    except Exception:
        db.rollback()
        raise
    
    return task

def delete_task(task_id: int, db: Session):
     task = get_task_by_id(task_id, db)
     
     try:
         db.delete(task)
         db.commit()
         
     except Exception:
         db.rollback()
         raise
     
     return {"message": "You'r Task is Deleted Successfully"}