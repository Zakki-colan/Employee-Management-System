from datetime import date
from pydantic import BaseModel, ConfigDict, Field, model_validator

class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    
    task_name: str = Field(min_length=2, max_length=100)
    description: str |None = None
    project_id: int
    assigned_to: int | None = None
    due_date: date
    priority: str = "MEDIUM"
    
    @model_validator(mode="after")
    def validate_priority(self):
        
        allowed_priorities = ["LOW", "MEDIUM", "HIGH"]
        
        if self.priority.upper() not in allowed_priorities:
            raise ValueError("Priority Must be LOW, MEDIUM, (or) HIGH")
        self.priority = self.priority.upper()
        
        return self
    
class TaskUpdate(TaskCreate):
    pass

class TaskStatusUpdate(BaseModel):
    status: str
    
    @model_validator(mode="after")
    def validate_status(self):
        
        allowed_statuses = ["TODO", "IN_PROGRESS", "COMPLETED", "ON_HOLD"]
        
        if self.status.upper() not in allowed_statuses:
            raise ValueError(
                "Status must be TODO, IN_PROGRESS, COMPLETED, or ON_HOLD"
            )
        self.status = self.status.upper()
        
        return self


class TaskEmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(validation_alias="full_name")


class TaskOptionResponse(BaseModel):
    id: int
    name: str


class TaskProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(validation_alias="project_name")


class TaskResponse(BaseModel) :
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    task_name: str
    description: str | None
    project: TaskProjectResponse
    assigned_to: TaskEmployeeResponse | None = Field(validation_alias="assigned_employee")
    due_date: date
    priority: TaskOptionResponse = Field(validation_alias="priority_option")
    status: TaskOptionResponse = Field(validation_alias="status_option")
    created_by: int
    
class TaskPaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    next_page: int | None
    previous_page: int | None
    items: list[TaskResponse]