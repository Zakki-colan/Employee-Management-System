from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AttendanceManualCreate(BaseModel):
    employee_id: int
    date: date
    check_in: datetime | None = None
    check_out: datetime | None = None
    status: Literal["PRESENT", "ABSENT", "HALF_DAY", "LATE"] = "PRESENT"


class AttendanceEmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(validation_alias="full_name")


class AttendanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    employee: AttendanceEmployeeResponse
    date: date
    check_in: datetime
    check_out: datetime | None
    status: str
    created_at: datetime | None = None
    

class AttendanceSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    check_in: datetime
    check_out: datetime | None
    status: str
    created_at: datetime | None = None


class AttendanceDayResponse(BaseModel):
    id: int
    employee: AttendanceEmployeeResponse
    date: date
    sessions: list[AttendanceSessionResponse]
    total_working_hours: str


class AttendancePaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    next_page: int | None
    previous_page: int | None
    items: list[AttendanceResponse]


class AttendanceDaysPaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    next_page: int | None
    previous_page: int | None
    items: list[AttendanceDayResponse]
