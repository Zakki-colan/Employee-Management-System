
from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.databased import get_db
from app.dependencies.auth import get_current_user
from app.models.attendance import Attendance
from app.models.department import Department
from app.models.employee import Employee
from app.models.leave import Leave
from app.models.user import User
from app.utils.response import success_response

router = APIRouter()


def _get_admin_dashboard(db: Session, _current_user: User):
    total_employees = db.query(Employee).count()
    total_departments = db.query(Department).count()
    total_leaves = db.query(Leave).count()

    pending_leaves = db.query(Leave).filter(Leave.status == "PENDING").count()
    total_attendance = db.query(Attendance).count()

    dashboard_data = {
        "total_employees": total_employees,
        "total_departments": total_departments,
        "total_leaves": total_leaves,
        "pending_leaves": pending_leaves,
        "total_attendance_records": total_attendance,
    }

    return success_response(
        message="Dashboard data retrieved successfully",
        data=dashboard_data,
        status_code=status.HTTP_200_OK,
    )


def _get_employee_dashboard(db: Session, current_user: User):
    employee = db.query(Employee).filter(Employee.user_id == current_user.id).first()
    user_data = {
        "id": current_user.id,
        "username": current_user.username,
        "email": current_user.email,
        "role": current_user.role,
        "is_active": current_user.is_active,
    }

    if not employee:
        return success_response(
            message="No employee profile is linked to this account",
            data={
                "user": user_data,
                "employee": None,
                "summary": {
                    "total_attendance_records": 0,
                    "total_leaves": 0,
                    "pending_leaves": 0,
                    "approved_leaves": 0,
                },
            },
            status_code=status.HTTP_200_OK,
        )

    total_attendance = (
        db.query(Attendance).filter(Attendance.employee_id == employee.id).count()
    )
    total_leaves = db.query(Leave).filter(Leave.employee_id == employee.id).count()
    pending_leaves = (
        db.query(Leave)
        .filter(Leave.employee_id == employee.id, Leave.status == "PENDING")
        .count()
    )
    approved_leaves = (
        db.query(Leave)
        .filter(Leave.employee_id == employee.id, Leave.status == "APPROVED")
        .count()
    )

    dashboard_data = {
        "user": user_data,
        "employee": {
            "id": employee.id,
            "full_name": employee.full_name,
            "phone_number": employee.phone,
            "hire_date": employee.hire_date,
            "position": employee.position,
            "salary": employee.salary,
            "department": {
                "id": employee.department.id,
                "name": employee.department.name,
                "description": employee.department.description,
            },
        },
        "summary": {
            "total_attendance_records": total_attendance,
            "total_leaves": total_leaves,
            "pending_leaves": pending_leaves,
            "approved_leaves": approved_leaves,
        },
    }

    return success_response(
        message="Employee dashboard data retrieved successfully",
        data=dashboard_data,
        status_code=status.HTTP_200_OK,
    )


_DASHBOARD_HANDLERS = {
    "ADMIN": _get_admin_dashboard,
    "SUPER_ADMIN": _get_admin_dashboard,
}


@router.get("/")
def get_dashboard(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    role = current_user.role.strip().upper()
    handler = _DASHBOARD_HANDLERS.get(role, _get_employee_dashboard)
    return handler(db, current_user)