from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.databased import Base


class Employee(Base):
    __tablename__ = "employees"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    
    full_name: Mapped[str] = mapped_column("name", String(100), nullable=False)
    
    phone: Mapped[str] = mapped_column( "phone_number", String(15), unique=True, nullable=False )
    
    hire_date: Mapped[date] = mapped_column(Date, nullable=False)
    
    position: Mapped[str] = mapped_column(String(100), nullable=False)
    
    is_active: Mapped[bool] = mapped_column( Boolean, default=True, nullable=False)
    
    salary: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    
    department_id: Mapped[int] = mapped_column( Integer, ForeignKey("departments.id"), nullable=False )
    
    user_id: Mapped[int] = mapped_column( Integer, ForeignKey("users.id"), nullable=False )
    
    user = relationship("User", back_populates="employee")
    
    department = relationship("Department", back_populates="employees")
    
    leaves = relationship( "Leave", foreign_keys="Leave.employee_id", back_populates="employee", )
    
    attendances = relationship("Attendance", back_populates="employee")
    
    projects = relationship( "Project", secondary="project_employees", back_populates="employees", )
    
    assets = relationship("Asset", back_populates="employee")

    expenses = relationship("Expense", back_populates="employee")