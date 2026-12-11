from datetime import date, datetime
from enum import IntEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

LeaveStatus = Literal["PENDING", "ACCEPTED", "REJECTED", "WITHDRAWN"]
LeaveHistoryStatus = Literal["ALL", LeaveStatus]
HalfDaySession = Literal[1, 2]


class HalfDaySessionSelection(IntEnum):
    FULL_DAY = 0
    SESSION_1 = 1
    SESSION_2 = 2


class LeaveCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    leave_type_id: int = Field(description="Use an active ID from GET /leaves/types.")
    start_date: date
    end_date: date
    reason: str = Field(min_length=3, max_length=500)
    half_day_session: HalfDaySessionSelection = Field(
        default=HalfDaySessionSelection.FULL_DAY,
        description="Select 0 for Full day, 1 for Session 1, or 2 for Session 2.",
    )
    assigned_to_user_id: int = Field(
        gt=0,
        description="User ID of the approver. Choose an ID from GET /leaves/approvers.",
    )

    @model_validator(mode="before")
    @classmethod
    def default_full_day_selection(cls, values):
        if isinstance(values, dict) and values.get("half_day_session") is None:
            return {
                **values,
                "half_day_session": HalfDaySessionSelection.FULL_DAY,
            }
        return values

    @model_validator(mode="after")
    def validate_dates(self):
        if self.end_date < self.start_date:
            raise ValueError("End date cannot be before the start date")

        if (
            self.half_day_session != HalfDaySessionSelection.FULL_DAY
            and self.start_date != self.end_date
        ):
            raise ValueError("Half-day leave must start and end on the same date")

        return self


class LeaveDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Literal["ACCEPTED", "REJECTED"]
    
class LeaveEmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(validation_alias="full_name")



class LeaveResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employees: LeaveEmployeeResponse | None = Field(validation_alias="employees")
    leave_type_id: int
    leave_type: str
    start_date: date
    end_date: date
    leave_days: float
    half_day_session: HalfDaySession | None
    reason: str | None
    status: str
    assigned_to_user_id: int | None
    approved_by: int | None
    created_at: datetime | None = None

class LeavePaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    next_page: int | None
    previous_page: int | None
    items: list[LeaveResponse]