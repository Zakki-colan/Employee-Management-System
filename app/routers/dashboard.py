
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
from app.services.attendance_service import get_daily_attendance_summary, local_now
from app.utils.response import success_response

router = APIRouter()


def _get_admin_dashboard(db: Session, _current_user: User):
    total_employees = db.query(Employee).count()
    active_employees = (
        db.query(Employee).filter(Employee.is_active.is_(True)).count()
    )
    total_departments = db.query(Department).count()
    total_leaves = db.query(Leave).count()

    pending_leaves = db.query(Leave).filter(Leave.status == "PENDING").count()
    approved_leaves = (
        db.query(Leave).filter(Leave.status.in_(("APPROVED", "ACCEPTED"))).count()
    )
    rejected_leaves = db.query(Leave).filter(Leave.status == "REJECTED").count()
    total_attendance = db.query(Attendance).count()
    today = local_now().date()
    today_attendance = db.query(Attendance).filter(Attendance.date == today)
    ongoing_check_ins = (
        db.query(Attendance).filter(Attendance.check_out.is_(None)).count()
    )

    dashboard_data = {
        "total_employees": total_employees,
        "active_employees": active_employees,
        "inactive_employees": total_employees - active_employees,
        "total_departments": total_departments,
        "total_leaves": total_leaves,
        "pending_leaves": pending_leaves,
        "approved_leaves": approved_leaves,
        "rejected_leaves": rejected_leaves,
        "total_attendance_records": total_attendance,
        "attendance_date": today.isoformat(),
        "today_attendance_records": today_attendance.count(),
        "employees_attended_today": today_attendance.with_entities(
            Attendance.employee_id
        ).distinct().count(),
        "ongoing_check_ins": ongoing_check_ins,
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
                "today_attendance": None,
                "upcoming_leave": None,
            },
            status_code=status.HTTP_200_OK,
        )

    now = local_now()
    today_attendance = get_daily_attendance_summary(
        employee.id, now.date(), db, now
    )
    upcoming_leave = (
        db.query(Leave)
        .filter(
            Leave.employee_id == employee.id,
            Leave.end_date >= now.date(),
            Leave.status.in_(("PENDING", "APPROVED", "ACCEPTED")),
        )
        .order_by(Leave.start_date.asc(), Leave.id.asc())
        .first()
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
        .filter(
            Leave.employee_id == employee.id,
            Leave.status.in_(("APPROVED", "ACCEPTED")),
        )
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
        "today_attendance": today_attendance,
        "upcoming_leave": (
            {
                "id": upcoming_leave.id,
                "leave_type": upcoming_leave.leave_type,
                "start_date": upcoming_leave.start_date,
                "end_date": upcoming_leave.end_date,
                "leave_days": upcoming_leave.leave_days,
                "status": upcoming_leave.status,
            }
            if upcoming_leave
            else None
        ),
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