from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy import func
from sqlalchemy.orm import Session
from app.models.employee import Employee
from app.models.expense import Expense
from app.models.user import User
from app.schemas.expense import ExpenseCreate, ExpenseDecision
from app.services.email_service import send_email

EXPENSE_APPROVER_ROLES = {
    "ADMIN",
    "SUPER_ADMIN",
    "MANAGER",
    "HR",
    "PROJECT_COORDINATOR",
}

def get_available_approvers(requester_id: int, db: Session):
    
    return db.query(User).filter(
            User.id != requester_id,
            User.is_active.is_(True),
            func.upper(func.trim(User.role)).in_(EXPENSE_APPROVER_ROLES),
        ).order_by(User.username, User.id).all()

def validate_approver(approver_id: int, requester_id: int, db: Session):

    approver = db.get(User, approver_id)

    if approver is None:
        raise HTTPException(status_code=404, detail="Approver not found")

    if approver.id == requester_id:
        raise HTTPException(status_code=400, detail="You cannot approve your own expense")

    if not approver.is_active:
        raise HTTPException(status_code=400, detail="Selected approver account is inactive")

    if approver.role.strip().upper() not in EXPENSE_APPROVER_ROLES:
        raise HTTPException(status_code=400, detail="Selected user is not an authorized expense approver")


def create_expense(employee_id: int, user_id: int, data: ExpenseCreate, db: Session):

    employee = db.query(Employee).filter(
        Employee.id == employee_id
    ).first()

    if employee is None:
        raise HTTPException(status_code=404, detail="Employee not found")

    validate_approver(data.assigned_to_user_id, user_id, db)

    duplicate = db.query(Expense).filter(
        Expense.employee_id == employee_id,
        Expense.category == data.category.value,
        Expense.amount == data.amount,
        Expense.expense_date == data.expense_date,
        Expense.description == data.description.strip(),
    ).first()

    if duplicate is not None:
        raise HTTPException(
            status_code=409,
            detail="An expense with the same employee, category, amount, date, and description already exists",
        )

    expense = Expense(
        employee_id=employee_id,
        category=data.category.value,
        amount=data.amount,
        currency="INR",
        expense_date=data.expense_date,
        description=data.description.strip(),
        receipt_url=str(data.receipt_url) if data.receipt_url else None,
        status="PENDING",
        assigned_to_user_id=data.assigned_to_user_id,
    )

    db.add(expense)
    db.commit()
    db.refresh(expense)

    approver = db.get(User, data.assigned_to_user_id)
    if approver:
        send_email(
            approver.email,
            "New expense request",
            (
                f"{employee.full_name} submitted an expense request "
                f"of {expense.currency} {expense.amount}. "
                "Please review it in the EMS."
            ),
        )

    return expense

def get_employee_expenses(employee_id: int, db: Session):
    return db.query(Expense).filter(Expense.employee_id == employee_id).order_by(Expense.id.desc()).all()

def get_all_expenses(db:Session, page: int = 1, page_size: int = 15):
    
    expense = (
            db.query(Expense)
            .order_by(Expense.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
    
    return expense
    
def get_expense_by_id(expense_id: int, db: Session):
    expense = db.query(Expense).filter(Expense.id == expense_id).first()
    
    if expense is None:
        raise HTTPException(status_code=404, detail= "Expense Not Found")
    
    return expense

def review_expense( expense_id: int, data: ExpenseDecision, reviewer_id: int, db: Session):
    expense =(
        db.query(Expense).filter(Expense.id == expense_id).with_for_update().first())
    
    if expense is None:
        raise HTTPException(status_code=404, detail= "Expenses not Found")
    
    if expense.status != "PENDING":
        raise HTTPException(status_code=400, detail="Expense has already been reviewed")
    
    if expense.assigned_to_user_id != reviewer_id:
        raise HTTPException(status_code=403, detail="You are not assigned to review this expense")
    
    expense.status = data.status
    expense.reviewed_by_user_id = reviewer_id
    expense.reviewed_at = datetime.now(timezone.utc)

    if data.status == "REJECTED":
        assert data.rejection_reason is not None
        expense.rejection_reason = data.rejection_reason.strip()
    else:
        expense.rejection_reason = None

    db.commit()
    db.refresh(expense)

    send_email(
        expense.employee.user.email,
        f"Expense request {expense.status.lower()}",
        (
            f"Hello {expense.employee.full_name},\n\n"
            f"Your expense request for {expense.currency} {expense.amount} "
            f"has been {expense.status.lower()}."
        ),
    )

    return expense
    
def mark_expense_paid(expense_id: int, db: Session):
    
    expense = (db.query(Expense).filter(Expense.id == expense_id).with_for_update().first())
    
    if expense is None:
        raise HTTPException(status_code=404, detail="Expense not Found")
    
    if expense.status != "APPROVED":
        raise HTTPException(status_code=400, detail="Only approved expenses can be marked as paid")
    
    expense.status = "PAID"
    expense.paid_at = datetime.now(timezone.utc)
    
    db.commit()
    db.refresh(expense)
    
    return expense

def delete_expense(expense_id: int, employee_id: int, db: Session):

    expense = get_expense_by_id(expense_id, db)

    if expense.employee_id != employee_id:
        raise HTTPException(
            status_code=403,
            detail="You can only delete your own expenses"
        )

    if expense.status != "PENDING":
        raise HTTPException(
            status_code=400,
            detail="Only pending expenses can be deleted"
        )

    db.delete(expense)
    db.commit()

    return True