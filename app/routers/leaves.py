from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.databased import get_db
from app.dependencies.auth import get_current_user, get_current_user_optional
from app.dependencies.permissions import (
    get_current_admin,
    get_current_leave_reviewer,
)
from app.models.leave import Leave
from app.models.user import User
from app.schemas.leave import (
    LeaveCreate,
    LeaveDecision,
    LeaveHistoryStatus,
    LeaveResponse,
    LeavePaginatedResponse,
)
from app.services import leave_service
from app.utils.response import error_response, success_response

router = APIRouter()


@router.post(
    "/",
    openapi_extra={
        "requestBody": {
            "content": {
                "application/json": {
                    "example": {
                        "leave_type_id": 2,
                        "start_date": "2026-12-01",
                        "end_date": "2026-12-01",
                        "reason": "Personal work",
                        "assigned_to_user_id": 3,
                    }
                }
            }
        }
    },
)
def apply_for_leave(
    data: LeaveCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_current_user_optional)] = None,
):
    if current_user is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication required",
        )
    if not current_user.employee:
        raise HTTPException(
            status_code=400,
            detail="Employee profile not found",
        )
    try:
        leave = leave_service.apply_leave(current_user.employee.id, data, db)
    except leave_service.InvalidLeaveType as exc:
        return error_response(
            message=exc.detail,
            status_code=exc.status_code,
            data={"available_leave_types": exc.available_types},
        )
    leave_data = LeaveResponse.model_validate(leave).model_dump(mode="json")
    return success_response(
        message="Leave application submitted successfully",
        data=leave_data,
        status_code=status.HTTP_201_CREATED,
    )


def serialize_leave_records(leaves: list[Leave], db: Session):
    records = []
    for leave in leaves:
        record = LeaveResponse.model_validate(leave)
        if record.leave_days == 0:
            record.leave_days = leave_service.calculate_leave_days(
                leave.start_date, leave.end_date, db
            )
        records.append(record.model_dump(mode="json"))
    return records


@router.get("/types")
def get_leave_types(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    return success_response(
        message="Available leave types retrieved successfully",
        data=[
            {"id": type_id, "name": name}
            for type_id, name in leave_service.get_available_leave_types(db).items()
        ],
        meta={
            "half_day_sessions": [
                {"id": 0, "name": "Full day"},
                {"id": 1, "name": "Session 1"},
                {"id": 2, "name": "Session 2"},
            ]
        },
    )


@router.get("/approvers")
def list_leave_approvers(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """List the approvers available when applying for leave."""
    if current_user.employee is None:
        raise HTTPException(status_code=400, detail="Employee profile not found")

    approvers = leave_service.get_leave_approvers(current_user.id, db)
    return success_response(
        message="Leave approvers retrieved successfully",
        data=[
            {
                "id": approver.id,
                "username": approver.username,
                "role": approver.role.strip().upper(),
            }
            for approver in approvers
        ],
    )


@router.get("/history")
def get_leave_history(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    status: LeaveHistoryStatus = "ALL",
):
    if not current_user.employee:
        raise HTTPException(status_code=400, detail="Employee profile not found")

    leaves = leave_service.get_employee_leaves(
        current_user.employee.id, db, status=None if status == "ALL" else status
    )
    return success_response(
        message="Your leave history retrieved successfully",
        data=serialize_leave_records(leaves, db),
    )


@router.get("/my-leaves")
def get_my_leaves(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    if not current_user.employee:
        raise HTTPException(status_code=400, detail="Employee profile not found")
    employee_id = current_user.employee.id
    all_leaves = leave_service.get_employee_leaves(employee_id, db)
    leaves, total = leave_service.get_employee_leaves_paginated(
        employee_id, db, page=page, page_size=page_size
    )
    total_pages = (total + page_size - 1) // page_size
    leave_data = LeavePaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": (
                min(page - 1, total_pages) if page > 1 and total_pages else None
            ),
            "items": serialize_leave_records(leaves, db),
        }
    ).model_dump(mode="json")
    balances = leave_service.get_employee_leave_balances(
        employee_id, all_leaves, db
    )

    return success_response(
        message="Your leave records retrieved successfully",
        data=leave_data,
        status_code=status.HTTP_200_OK,
        meta={
            "leave_balances": [
                {
                    "year": balance.year,
                    "leave_type": balance.leave_type,
                    "total_days": balance.total_days,
                    "used_days": balance.used_days,
                    "remaining_days": (balance.total_days - balance.used_days),
                }
                for balance in balances
            ]
        },
    )


@router.get("/")
def get_all_leaves(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    leaves = leave_service.get_all_leaves(db=db, page=page, page_size=page_size)
    total = db.query(Leave).count()
    total_pages = (total + page_size - 1) // page_size
    leave_data = LeavePaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": (
                min(page - 1, total_pages) if page > 1 and total_pages else None
            ),
            "items": leaves,
        }
    ).model_dump(mode="json")

    return success_response(
        message="All leave records retrieved successfully",
        data=leave_data,
        status_code=status.HTTP_200_OK,
    )


@router.patch("/{leave_id}/review")
def review_leave(
    leave_id: int,
    data: LeaveDecision,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_leave_reviewer)],
):
    leave = leave_service.review_leave(leave_id, data, current_user.id, db)
    return success_response(
        message="Leave request reviewed successfully",
        data=LeaveResponse.model_validate(leave).model_dump(mode="json"),
        status_code=status.HTTP_200_OK,
    )


@router.patch("/{leave_id}/withdraw")
def withdraw_leave(
    leave_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    """Withdraw your approved leave on or before its start date and restore the balance."""
    if current_user.employee is None:
        raise HTTPException(status_code=400, detail="Employee profile not found")

    leave = getattr(leave_service, "withdraw_leave")(
        leave_id, current_user.employee.id, db
    )
    return success_response(
        message="Leave request withdrawn successfully",
        data=serialize_leave_records([leave], db)[0],
    )


@router.delete("/{leave_id}")
def delete_leave(
    leave_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    leave = db.query(Leave).filter(Leave.id == leave_id).first()

    if not leave:
        raise HTTPException(
            status_code=404,
            detail="Leave request not found",
        )
    is_admin = current_user.role.upper() in {
        "ADMIN",
        "SUPER_ADMIN",
    }
    is_owner = (
        current_user.employee is not None
        and current_user.employee.id == leave.employee_id
    )
    if not is_admin and not is_owner:
        raise HTTPException(
            status_code=403,
            detail="Permission denied",
        )
    leave_service.delete_leave(leave_id, db)

    return success_response(
        message="Leave request deleted successfully",
        data={},
        status_code=status.HTTP_200_OK,
    )
