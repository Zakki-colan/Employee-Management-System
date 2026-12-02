from typing import Annotated
from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from app.databased import get_db
from app.dependencies.permissions import get_current_admin
from app.models.user import User
from app.schemas.project import (
    ProjectAssignment,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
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
                     ):
    projects = project_service.get_all_project(db)
    
    project_data = [ ProjectResponse.model_validate(project).model_dump(mode="json") for project in projects]
    
    return success_response(
        message="Projects retrieved successfully",
        data=project_data,
        status_code=status.HTTP_200_OK,
    )
    
@router.get("/{project_id}")
def get_project_by_id(project_id:int, db: Annotated[Session, Depends(get_db)], Admin:Annotated[User, Depends(get_current_admin)],):
    project = project_service.get_project_by_id(project_id, db)
    
    project_data = ProjectResponse.model_validate(project).model_dump(mode="json")
    
    return success_response(message="You'r Project retrieved Successfully!", data= project_data, status_code=status.HTTP_200_OK,)


@router.put("/{project_id}/employees")
def assign_project_employees(
    project_id: int,
    data: ProjectAssignment,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    project = project_service.assign_project_employees(project_id, data, db)
    project_data = ProjectResponse.model_validate(project).model_dump(mode="json")

    return success_response(
        message="Project employees assigned successfully",
        data=project_data,
        status_code=status.HTTP_200_OK,
    )


@router.put("/{project_id}")
def update_project( project_id: int, data:ProjectUpdate, db:Annotated[Session, Depends(get_db)], admin:Annotated[User, Depends(get_current_admin)],):
    
    project = project_service.update_project(project_id, data, db)
    
    project_data = ProjectResponse.model_validate(project).model_dump(mode="json")
    
    return success_response(message="You'r Project Update Successfully.!", data=project_id, status_code=status.HTTP_200_OK,)

@router.delete("/{project_id}")
def delete_project(project_id: int, db: Annotated[Session,Depends(get_db)], Admin:Annotated[User, Depends(get_current_admin)],):
    project_service.delete_project(project_id, db)
    
    return success_response(message="You'r Project Deleted Successfully.!", data={}, status_code=status.HTTP_200_OK,)