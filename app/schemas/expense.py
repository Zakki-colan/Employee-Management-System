from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Literal
from pydantic import (BaseModel, ConfigDict, HttpUrl, Field, model_validator)


class ExpenseCategory(str, Enum):
    TRAVEL = "TRAVEL"
    FOOD = "FOOD"
    ACCOMMODATION = "ACCOMMODATION"
    OFFICE_SUPPLIES = "OFFICE_SUPPLIES"
    INTERNET = "INTERNET"
    OTHER = "OTHER"
    
class ExpenseCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    
    category: ExpenseCategory
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    expense_date: date
    description: str = Field(min_length=3, max_length=500)
    receipt_url: HttpUrl | None = None
    assigned_to_user_id: int = Field(gt=0, description="Select an approver from GET /expenses/approvers")
    
    
class ExpenseDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    
    status: Literal["APPROVED", "REJECTED"]
    rejection_reason: str | None = Field( default=None, max_length=500 )
    
    @model_validator(mode="after")
    def validate_decision(self):
        if self.status == "REJECTED":
            if not self.rejection_reason or not self.rejection_reason.strip():
                raise ValueError("Rejection reason is not required for approval")
        return self
        
class ExpenseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    employee_id: int
    employee_name: str
    category:str
    amount: Decimal
    currency: str
    expense_date:date
    description: str
    receipt_url: str | None
    status: str
    assigned_to_user_id: int
    # reviewed_by_user_id: int | None
    rejection_reason: str | None
    created_at: datetime | None
    reviewed_at: datetime | None
    paid_at: datetime | None
    
class ExpensePaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    next_page: int | None
    previous_page: int | None
    items: list[ExpenseResponse]