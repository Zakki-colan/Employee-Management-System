from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from app.databased import get_db
from app.models.user import User
from app.models.expense import Expense
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import (
    get_current_admin,
    get_current_leave_reviewer,
)
from app.schemas.expense import (
    ExpenseCreate,
    ExpenseDecision,
    ExpenseResponse,
    ExpensePaginatedResponse,
)
from app.services import expense_service
from app.utils.response import success_response


router = APIRouter()


# 1. Get available approvers

@router.get("/approvers")
def get_expense_approvers(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):

    if current_user.employee is None:
        raise HTTPException(
            status_code=400,
            detail="Employee profile not found"
        )

    approvers = expense_service.get_available_approvers(
        current_user.id, db
    )

    return success_response(
        message="Expense approvers retrieved successfully",
        data=[
            {
                "id": approver.id,
                "username": approver.username,
                "role": approver.role.strip().upper(),
            }
            for approver in approvers
        ],
    )



@router.post("/")
def create_expense(
    data: ExpenseCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):

    if current_user.employee is None:
        raise HTTPException(
            status_code=400,
            detail="Employee profile not found"
        )

    expense = expense_service.create_expense(
        current_user.employee.id,
        current_user.id,
        data,
        db,
    )

    return success_response(
        message="Expense submitted successfully",
        data=ExpenseResponse.model_validate(expense).model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
    )


@router.get("/my")
def get_my_expenses(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):

    if current_user.employee is None:
        raise HTTPException(
            status_code=400,
            detail="Employee profile not found"
        )

    expenses = expense_service.get_employee_expenses(
        current_user.employee.id, db
    )
    
    total = len(expenses)
    total_pages = (total + page_size - 1) // page_size
    start = (page - 1) * page_size
    asset_data = ExpensePaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": page - 1 if page > 1 else None,
            "items": expenses[start : start + page_size],
        }
        ).model_dump(mode="json")

    return success_response(
        message="Your expenses retrieved successfully",
        data=[
            ExpenseResponse.model_validate(expense).model_dump(mode="json")
            for expense in expenses
        ],
    )


@router.get("/")
def get_all_expenses(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100)
):

    expenses = expense_service.get_all_expenses(db=db, page=page, page_size=page_size)
    total = db.query(Expense).count()
    total_pages = (total + page_size - 1) // page_size
    expense_data = ExpensePaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": (
                min(page - 1, total_pages) if page > 1 and total_pages else None
            ),
            "items": expenses,
        }
    ).model_dump(mode="json")

    return success_response(
        message="All expenses retrieved successfully",
        data=expense_data,
    )


@router.get("/{expense_id}")
def get_expense_by_id(
    expense_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):

    expense = expense_service.get_expense_by_id(
        expense_id, db
    )

    is_admin = current_user.role.strip().upper() in {
        "ADMIN", "SUPER_ADMIN"
    }

    is_owner = (
        current_user.employee is not None
        and current_user.employee.id == expense.employee_id
    )

    is_approver = expense.assigned_to_user_id == current_user.id

    if not (is_admin or is_owner or is_approver):
        raise HTTPException(
            status_code=403,
            detail="You do not have permission to access this expense"
        )

    return success_response(
        message="Expense retrieved successfully",
        data=ExpenseResponse.model_validate(expense).model_dump(mode="json"),
    )



@router.patch("/{expense_id}/review")
def review_expense(
    expense_id: int,
    data: ExpenseDecision,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_leave_reviewer)],
):

    expense = expense_service.review_expense(
        expense_id,
        data,
        current_user.id,
        db,
    )

    return success_response(
        message="Expense reviewed successfully",
        data=ExpenseResponse.model_validate(expense).model_dump(mode="json"),
    )



@router.patch("/{expense_id}/pay")
def mark_expense_paid(
    expense_id: int,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):

    expense = expense_service.mark_expense_paid(
        expense_id, db
    )

    return success_response(
        message="Expense reimbursement marked as paid",
        data=ExpenseResponse.model_validate(expense).model_dump(mode="json"),
    )



@router.delete("/{expense_id}")
def delete_expense(
    expense_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):

    if current_user.employee is None:
        raise HTTPException(
            status_code=400,
            detail="Employee profile not found"
        )

    expense_service.delete_expense(
        expense_id,
        current_user.employee.id,
        db,
    )

    return success_response(
        message="Expense deleted successfully",
        data={},
        status_code=status.HTTP_200_OK,
    )
