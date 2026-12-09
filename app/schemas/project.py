from datetime import date
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator


PositiveEmployeeId = Annotated[int, Field(gt=0)]


class ProjectCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    
    project_name: str = Field(min_length=2, max_length=100)
    description: str | None = None
    start_date: date
    deadline: date
    
    @model_validator(mode="after")
    def validate_dates(self):
        if self.deadline < self.start_date:
            raise ValueError("Deadline can't be before start date")
        return self
    
class ProjectUpdate(ProjectCreate):
    pass


class ProjectStatusUpdate(BaseModel):
    status: str

    @model_validator(mode="after")
    def validate_status(self):
        allowed_statuses = {"PLANNED", "IN_PROGRESS", "COMPLETED", "ON_HOLD"}
        normalized_status = self.status.upper()
        if normalized_status not in allowed_statuses:
            raise ValueError(
                "Status must be PLANNED, IN_PROGRESS, COMPLETED, or ON_HOLD"
            )
        self.status = normalized_status
        return self


class ProjectAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")

    employee_ids: list[PositiveEmployeeId] = Field(default_factory=list)

    @model_validator(mode="after")
    def validate_unique_employee_ids(self):
        if len(self.employee_ids) != len(set(self.employee_ids)):
            raise ValueError("Employee IDs must not contain duplicates")
        return self


class ProjectEmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    status: str


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    project_name: str
    description: str | None
    start_date: date
    deadline: date
    # status: str
    created_by: int
    employees: list[ProjectEmployeeResponse]

class ProjectPaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    next_page: int | None
    previous_page: int | None
    items: list[ProjectResponse]