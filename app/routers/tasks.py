from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.databased import get_db
from app.dependencies.permissions import get_current_admin
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.task import (TaskCreate, TaskUpdate, TaskStatusUpdate, TaskResponse, TaskPaginatedResponse)
from app.services import task_service
from app.utils.response import success_response
from app.models.task import Task

router = APIRouter()

@router.post("/")
def create_task(data:TaskCreate, db: Annotated[Session,Depends(get_db)], admin: Annotated[User, Depends(get_current_admin)],):
    task = task_service.create_task(data, admin.id, db)
    
    task_data = TaskResponse.model_validate(task).model_dump(mode="json")
    
    return success_response(message="You'r Task Created Successfully", data=task_data, status_code=status.HTTP_201_CREATED)

@router.get("/")
def get_all_tasks(db:Annotated[Session, Depends(get_db)], admin: Annotated[User, Depends(get_current_admin)], page: int = Query(1, ge=1), page_size: int = Query(15, ge=1, le=100)):
    
    tasks = task_service.get_all_tasks(
            db=db,
            page=page,
            page_size=page_size
        )
    total = db.query(Task).count()
    total_pages = (total + page_size - 1) // page_size
    task_data = TaskPaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": (
                min(page - 1, total_pages) if page > 1 and total_pages else None
            ),
            "items": tasks,
        }
    ).model_dump(mode="json")
    
    return success_response(
        message="Tasks retrieved successfully",
        data=task_data,
        status_code=status.HTTP_200_OK,
    )


@router.get("/my")
def get_my_tasks(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    if current_user.employee is None:
        raise HTTPException(
            status_code=404,
            detail="Employee profile is not linked to this account",
        )

    tasks = task_service.get_my_tasks(current_user.employee.id, db)
    total = len(tasks)
    total_pages = (total + page_size - 1) // page_size
    start = (page - 1) * page_size
    task_data = TaskPaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": page - 1 if page > 1 else None,
            "items": tasks[start : start + page_size],
        }
    ).model_dump(mode="json")

    return success_response(
        message="My tasks retrieved successfully",
        data=task_data,
        status_code=status.HTTP_200_OK,
    )

@router.get("/{task_id}")
def get_task_by_id(
    task_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    task = task_service.get_task_by_id(task_id, db)
    role = current_user.role.strip().upper()
    if role not in {"ADMIN", "SUPER_ADMIN"}:
        if current_user.employee is None or task.assigned_to != current_user.employee.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view this task",
            )
    
    task_data = TaskResponse.model_validate(task).model_dump(mode="json")
    
    return success_response(
        message="Tasks Retrived Successfully", data=task_data, status_code=status.HTTP_200_OK )
    
@router.put("/{task_id}")
def update_task(task_id:int, data: TaskUpdate, db: Annotated[Session, Depends(get_db)], Admin: Annotated[User, Depends(get_current_admin)],):
    task = task_service.update_task(task_id, data, db)
    
    task_data = TaskResponse.model_validate(task).model_dump(mode="json")
    
    return success_response(
        message="Task Update Successfully", data=task_data, status_code=status.HTTP_200_OK )
    
@router.patch("/{task_id}/status")
def update_task_status(
    task_id: int,
    data: TaskStatusUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    role = current_user.role.strip().upper()
    employee_id = None
    if role not in {"ADMIN", "SUPER_ADMIN"}:
        if current_user.employee is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee profile is not linked to this account",
            )
        employee_id = current_user.employee.id

    task = task_service.update_task_status(
        task_id,
        data.status,
        db,
        employee_id=employee_id,
    )
    
    task_data = TaskResponse.model_validate(task).model_dump(mode="json")
    
    return success_response(
        message="Task Status Update Successfully", data=task_data, status_code=status.HTTP_200_OK
    )
    
@router.delete("/{task_id}")
def delete_task(task_id: int, db: Annotated[Session, Depends(get_db)], admin: Annotated[User, Depends(get_current_admin)],):
    
    task = task_service.delete_task(task_id, db)
    
    return success_response(
        message="You'r Task Deleted Successuflly", data={}, status_code=status.HTTP_200_OK
    )