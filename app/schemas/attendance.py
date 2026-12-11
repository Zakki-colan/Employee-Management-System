from datetime import date, datetime, timezone
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field, field_serializer

INDIA_TZ = ZoneInfo("Asia/Kolkata")


def _to_india_time(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(INDIA_TZ)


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

    @field_serializer("check_in", "check_out", "created_at", when_used="json")
    def serialize_times_as_india(self, value: datetime | None) -> datetime | None:
        return _to_india_time(value)


class AttendanceSessionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    check_in: datetime
    check_out: datetime | None
    created_at: datetime | None = None

    @field_serializer("check_in", "check_out", "created_at", when_used="json")
    def serialize_times_as_india(self, value: datetime | None) -> datetime | None:
        return _to_india_time(value)


class AttendanceDayResponse(BaseModel):
    id: int
    employee: AttendanceEmployeeResponse
    date: date
    sessions: list[AttendanceSessionResponse]
    total_working_hours: str
    attendance_status: str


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
