from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException

from app.models import Department, Employee, User
from app.models.expense import Expense
from app.schemas.expense import ExpenseCategory, ExpenseCreate
from app.services.expense_service import create_expense, review_expense
from app.schemas.expense import ExpenseDecision


def test_create_expense_rejects_duplicate_even_if_already_approved(db_session):
    requester = User(
        username="expense-requester",
        email="expense-requester@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    approver = User(
        username="expense-approver",
        email="expense-approver@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    department = Department(name="Expense Tests")
    db_session.add_all([requester, approver, department])
    db_session.flush()

    employee = Employee(
        full_name="Expense Requester",
        phone="9876543210",
        hire_date=date(2026, 1, 1),
        position="Analyst",
        salary=Decimal("50000"),
        user_id=requester.id,
        department_id=department.id,
    )
    db_session.add(employee)
    db_session.commit()

    data = ExpenseCreate(
        category=ExpenseCategory.TRAVEL,
        amount=Decimal("1250.00"),
        expense_date=date(2026, 12, 7),
        description="Taxi to client",
        assigned_to_user_id=approver.id,
    )

    first_expense = create_expense(employee.id, requester.id, data, db_session)
    first_expense.status = "APPROVED"
    db_session.commit()

    with pytest.raises(HTTPException) as error:
        create_expense(employee.id, requester.id, data, db_session)

    assert error.value.status_code == 409
    assert db_session.query(Expense).filter_by(employee_id=employee.id).count() == 1

    different_expense = data.model_copy(update={"amount": Decimal("1300.00")})
    create_expense(employee.id, requester.id, different_expense, db_session)
    assert db_session.query(Expense).filter_by(employee_id=employee.id).count() == 2


def test_review_expense_approval_returns_reviewed_expense(db_session):
    requester = User(
        username="approval-requester",
        email="approval-requester@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    approver = User(
        username="expense-approver",
        email="expense-approver@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    department = Department(name="Approval Tests")
    db_session.add_all([requester, approver, department])
    db_session.flush()

    employee = Employee(
        full_name="Approval Requester",
        phone="9876543211",
        hire_date=date(2026, 1, 1),
        position="Analyst",
        salary=Decimal("50000"),
        user_id=requester.id,
        department_id=department.id,
    )
    db_session.add(employee)
    db_session.flush()

    expense = Expense(
        employee_id=employee.id,
        category="TRAVEL",
        amount=Decimal("1250.00"),
        currency="INR",
        expense_date=date(2026, 12, 7),
        description="Taxi to client",
        status="PENDING",
        assigned_to_user_id=approver.id,
    )
    db_session.add(expense)
    db_session.commit()

    reviewed = review_expense(
        expense.id,
        ExpenseDecision(status="APPROVED"),
        approver.id,
        db_session,
    )

    assert reviewed is not None
    assert reviewed.status == "APPROVED"
    assert reviewed.reviewed_by_user_id == approver.id
    assert reviewed.reviewed_at is not None
