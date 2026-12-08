from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.databased import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import get_current_admin
from app.models.employee import Employee
from app.models.user import User
from app.schemas.employee import (
    EmployeeCreate,
    EmployeePaginatedResponse,
    EmployeePatch,
    EmployeeResponse,
    EmployeeSelfUpdate,
    EmployeeUpdate,
)
from app.services import employee_service
from app.utils.response import success_response

router = APIRouter()


@router.get("/")
def get_employees(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    result = employee_service.get_all_employees(
        db,
        page=page,
        page_size=page_size,
    )

    employee_data = EmployeePaginatedResponse.model_validate(result).model_dump(
        mode="json"
    )

    return success_response(
        message="Employees retrieved successfully",
        data=employee_data,
        status_code=status.HTTP_200_OK,
    )


@router.get("/inactive")
def get_inactive_employees(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_admin)],
):
    return db.query(Employee).filter(Employee.is_active.is_(False)).all()


@router.get("/{employee_id}")
def get_employee_by_id(
    employee_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    employee = employee_service.get_employee_by_id(
        employee_id,
        db,
    )

    role = current_user.role.upper()

    if role == "EMPLOYEE":
        if not current_user.employee:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Employee profile not found",
            )

        if current_user.employee.id != employee_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You are not authorized to view this employee profile",
            )

    elif role not in {"ADMIN", "SUPER_ADMIN"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not authorized to view employee profiles",
        )

    employee_data = EmployeeResponse.model_validate(employee).model_dump(mode="json")

    return success_response(
        message="Employee retrieved successfully",
        data=employee_data,
        status_code=status.HTTP_200_OK,
    )


@router.post("/")
def create_employee(
    data: EmployeeCreate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    employee = employee_service.create_employee(data, db)

    employee_data = EmployeeResponse.model_validate(employee).model_dump(mode="json")

    return success_response(
        message="Employee created successfully",
        data=employee_data,
        status_code=status.HTTP_201_CREATED,
    )


@router.put("/{employee_id}")
def update_employee(
    employee_id: int,
    data: EmployeeUpdate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    employee = employee_service.update_employee(
        employee_id,
        data,
        db,
    )

    employee_data = EmployeeResponse.model_validate(employee).model_dump(mode="json")

    return success_response(
        message="Employee updated successfully",
        data=employee_data,
        status_code=status.HTTP_200_OK,
    )


@router.patch("/{employee_id}/activate")
def activate_employee(
    employee_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_admin)],
):
    result = employee_service.activate_employee(employee_id, db)
    return success_response(
        message="Employee activated successfully",
        data=result,
        status_code=status.HTTP_200_OK,
    )


@router.patch("/me")
def update_my_profile(
    data: EmployeeSelfUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    if not current_user.employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee profile not found",
        )

    employee = employee_service.update_own_profile(
        current_user.employee.id,
        data,
        db,
    )

    employee_data = EmployeeResponse.model_validate(employee).model_dump(mode="json")

    return success_response(
        message="Your profile updated successfully",
        data=employee_data,
        status_code=status.HTTP_200_OK,
    )


@router.patch("/{employee_id}")
def patch_employee(
    employee_id: int,
    data: EmployeePatch,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    employee = employee_service.patch_employee(
        employee_id,
        data,
        db,
    )

    employee_data = EmployeeResponse.model_validate(employee).model_dump(mode="json")

    return success_response(
        message="Employee updated successfully",
        data=employee_data,
        status_code=status.HTTP_200_OK,
    )


@router.delete("/{employee_id}")
def delete_employee(
    employee_id: int,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    result = employee_service.delete_employee(employee_id, db)

    return success_response(
        message="Employee deactivated successfully",
        data=result,
        status_code=status.HTTP_200_OK,
    )
