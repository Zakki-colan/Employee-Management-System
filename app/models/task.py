from datetime import date
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import Date, ForeignKey, Integer, String, Text
from app.databased import Base

TASK_PRIORITY_IDS = {"LOW": 1, "MEDIUM": 2, "HIGH": 3}
TASK_STATUS_IDS = {
    "TODO": 1,
    "IN_PROGRESS": 2,
    "COMPLETED": 3,
    "ON_HOLD": 4,
}


class Task(Base):
    __tablename__ = "tasks"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    
    task_name: Mapped[str] = mapped_column(String(100), nullable= False)
    
    description: Mapped[str | None] = mapped_column(Text, nullable= True)
    
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id"), nullable= False)
    
    assigned_to: Mapped[int | None] = mapped_column(ForeignKey("employees.id"), nullable= True)
    
    due_date: Mapped[date] = mapped_column(Date, nullable=False)
    
    priority: Mapped[str] = mapped_column(String(20), default="MEDIUM", nullable=False)
    
    status: Mapped[str] = mapped_column(String(30), default="TODO", nullable=False)
    
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False)
    
    project = relationship("Project", foreign_keys=[project_id])
    assigned_employee = relationship("Employee", foreign_keys=[assigned_to])

    @property
    def priority_option(self) -> dict[str, int | str]:
        return {"id": TASK_PRIORITY_IDS[self.priority], "name": self.priority}

    @property
    def status_option(self) -> dict[str, int | str]:
        return {"id": TASK_STATUS_IDS[self.status], "name": self.status}
