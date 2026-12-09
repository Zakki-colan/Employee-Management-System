from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.databased import get_db
from app.dependencies.permissions import get_current_admin
from app.models.project import Project
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.schemas.project import (
    ProjectAssignment,
    ProjectCreate,
    ProjectResponse,
    ProjectStatusUpdate,
    ProjectUpdate,
    ProjectPaginatedResponse
)
from app.services import project_service
from app.utils.response import success_response

router = APIRouter()

@router.post("/")
def create_project(
    data: ProjectCreate,
    db: Annotated[Session, Depends(get_db)],
    admin:Annotated[User, Depends(get_current_admin)],
):
    project = project_service.create_project(data, admin.id, db)
    
    projec_data = ProjectResponse. model_validate(project).model_dump(mode="json")
    
    return success_response(message="You'r Project Created Successfully!", data=projec_data, status_code=status.HTTP_201_CREATED)

@router.get("/")
def get_all_projects(db:Annotated[Session, Depends(get_db)], 
                     admin: Annotated[User, Depends(get_current_admin)],
                     page: int = Query(1, ge=1),
                     page_size: int = Query(15, ge=1, le=100),
):
    projects = project_service.get_all_project(db, page, page_size)
    total = db.query(Project).count()
    total_pages = (total + page_size - 1) // page_size
    project_data = ProjectPaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": (
                min(page - 1, total_pages) if page > 1 and total_pages else None
            ),
            "items": project_service.serialize_projects(projects, db),
        }
    ).model_dump(mode="json")

    return success_response(
        message="Projects retrieved successfully",
        data=project_data,
        status_code=status.HTTP_200_OK,
    )

@router.get("/my")
def get_my_projects(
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

    projects = project_service.get_my_projects(current_user.employee.id, db)
    total = len(projects)
    total_pages = (total + page_size - 1) // page_size
    start = (page - 1) * page_size
    asset_data = ProjectPaginatedResponse.model_validate(
            {
                "total": total,
                "page": page,
                "page_size": page_size,
                "total_pages": total_pages,
                "next_page": page + 1 if page < total_pages else None,
                "previous_page": page - 1 if page > 1 else None,
                "items": project_service.serialize_projects(
                    projects[start : start + page_size], db
                ),
            }
        ).model_dump(mode="json")

    return success_response(
        message="My projects retrieved successfully",
        data=asset_data,
        status_code=status.HTTP_200_OK,
    )

@router.get("/{project_id}")
def get_project_by_id(
    project_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    project = project_service.get_project_by_id(project_id, db)
    role = current_user.role.strip().upper()
    if role not in {"ADMIN", "SUPER_ADMIN"}:
        if current_user.employee is None or all(
            employee.id != current_user.employee.id for employee in project.employees
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view this project",
            )
    
    project_data = ProjectResponse.model_validate(
        project_service.serialize_projects([project], db)[0]
    ).model_dump(mode="json")
    
    return success_response(message="You'r Project retrieved Successfully!", data= project_data, status_code=status.HTTP_200_OK,)

@router.put("/{project_id}/employees")
def assign_project_employees(
    project_id: int,
    data: ProjectAssignment,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    project = project_service.assign_project_employees(project_id, data, db)
    project_data = ProjectResponse.model_validate(
        project_service.serialize_projects([project], db)[0]
    ).model_dump(mode="json")

    return success_response(
        message="Project employees assigned successfully",
        data=project_data,
        status_code=status.HTTP_200_OK,
    )


@router.patch("/{project_id}/status")
def update_project_status(
    project_id: int,
    data: ProjectStatusUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if current_user.employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee profile is not linked to this account",
        )

    project = project_service.update_project_status(
        project_id,
        data.status,
        current_user.employee.id,
        db,
    )
    project_data = ProjectResponse.model_validate(
        project_service.serialize_projects([project], db)[0]
    ).model_dump(mode="json")
    return success_response(
        message="Project status updated successfully",
        data=project_data,
        status_code=status.HTTP_200_OK,
    )


@router.put("/{project_id}")
def update_project( project_id: int, data:ProjectUpdate, db:Annotated[Session, Depends(get_db)], admin:Annotated[User, Depends(get_current_admin)],):
    
    project = project_service.update_project(project_id, data, db)
    
    project_data = ProjectResponse.model_validate(
        project_service.serialize_projects([project], db)[0]
    ).model_dump(mode="json")
    
    return success_response(message="You'r Project Update Successfully.!", data=project_id, status_code=status.HTTP_200_OK,)

@router.delete("/{project_id}")
def delete_project(project_id: int, db: Annotated[Session,Depends(get_db)], Admin:Annotated[User, Depends(get_current_admin)],):
    project_service.delete_project(project_id, db)
    
    return success_response(message="You'r Project Deleted Successfully.!", data={}, status_code=status.HTTP_200_OK,)