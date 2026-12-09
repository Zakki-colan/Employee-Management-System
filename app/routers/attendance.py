from datetime import date
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from app.databased import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import get_current_admin
from app.models.attendance import Attendance
from app.models.user import User
from app.schemas.attendance import (
    AttendanceDaysPaginatedResponse,
    AttendancePaginatedResponse,
    AttendanceResponse,
)
from app.services import attendance_service
from app.utils.response import success_response

router = APIRouter()


def get_employee_id(current_user: User) -> int:
    if not current_user.employee:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Employee profile is not linked to this account. "
                "Create or link an employee profile before using attendance."
            ),
        )
    return current_user.employee.id


@router.post("/check-in")
def check_in(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    employee_id = get_employee_id(current_user)

    attendance = attendance_service.check_in(employee_id, db)

    attendance_data = AttendanceResponse.model_validate(attendance).model_dump(
        mode="json"
    )

    return success_response(
        message="Check-in successful",
        data=attendance_data,
        status_code=status.HTTP_201_CREATED,
    )


@router.post("/check-out")
def check_out(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    employee_id = get_employee_id(current_user)

    attendance = attendance_service.check_out(employee_id, db)

    attendance_data = AttendanceResponse.model_validate(attendance).model_dump(
        mode="json"
    )

    return success_response(
        message="Check-out successful",
        data=attendance_data,
        status_code=status.HTTP_200_OK,
    )


@router.get("/my-attendance")
def get_my_attendance(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    employee_id = get_employee_id(current_user)

    attendance_days, total = attendance_service.get_grouped_employee_attendance(
        employee_id,
        db,
        page=page,
        page_size=page_size,
    )

    total_pages = (total + page_size - 1) // page_size
    attendance_data = AttendanceDaysPaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": (
                min(page - 1, total_pages) if page > 1 and total_pages else None
            ),
            "items": attendance_days,
        }
    ).model_dump(mode="json")

    return success_response(
        message="Your attendance records retrieved successfully",
        data=attendance_data,
        status_code=status.HTTP_200_OK,
    )


@router.get("/my-attendance/today")
def get_my_today_attendance(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    employee_id = get_employee_id(current_user)
    summary = attendance_service.get_today_attendance_summary(employee_id, db)
    return success_response(
        message="Today's attendance retrieved successfully",
        data=summary,
        status_code=status.HTTP_200_OK,
    )



@router.get("/")
def get_all_attendance(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
    employee_id: int | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    attendances = attendance_service.get_all_attendance(
        db=db,
        employee_id=employee_id,
        page=page,
        page_size=page_size
    )

    attendance_query = db.query(Attendance)
    if employee_id is not None:
        attendance_query = attendance_query.filter(
            Attendance.employee_id == employee_id
        )
    total = attendance_query.count()
    total_pages = (total + page_size - 1) // page_size
    attendance_data = AttendancePaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": (
                min(page - 1, total_pages) if page > 1 and total_pages else None
            ),
            "items": attendances,
        }
    ).model_dump(mode="json")

    return success_response(
        message="Attendance records retrieved successfully",
        data=attendance_data,
        status_code=status.HTTP_200_OK,
    )


@router.get("/employee/{employee_id}/daily")
def get_employee_daily_attendance(
    employee_id: int,
    attendance_date: date,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    summary = attendance_service.get_daily_attendance_summary(
        employee_id, attendance_date, db
    )
    return success_response(
        message="Employee daily attendance retrieved successfully",
        data=summary,
        status_code=status.HTTP_200_OK,
    )


@router.get("/employee/{employee_id}/monthly")
def get_employee_monthly_attendance(
    employee_id: int,
    year: int,
    month: int,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    summary = attendance_service.get_monthly_attendance_summary(
        employee_id, year, month, db
    )
    return success_response(
        message="Employee monthly attendance retrieved successfully",
        data=summary,
    )


@router.post("/send-missing-reminders")
def send_missing_attendance_reminders(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    result = attendance_service.send_missing_attendance_reminders(db)
    return success_response(
        message="Attendance reminders sent",
        data=result,
        status_code=status.HTTP_200_OK,
    )
