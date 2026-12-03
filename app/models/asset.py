from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import Date, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.databased import Base

class Asset(Base):
    __tablename__ = "assets"
    
    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    
    asset_name: Mapped[str] = mapped_column(String(100), nullable= False)
    
    asset_type: Mapped[str] = mapped_column(String(30), nullable=False)
    
    serial_number: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    
    purchase_date: Mapped[date] = mapped_column(Date, nullable=False)
    
    purchase_price: Mapped[Decimal] = mapped_column(Numeric(10,2),  nullable=False)
    
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    
    status: Mapped[str] = mapped_column(String(30), default="AVAILABLE", nullable=False)
    
    employee_id: Mapped[int | None] = mapped_column( Integer, ForeignKey("employees.id", ondelete="SET NULL"), nullable=True, )
    
    assigned_at: Mapped[datetime | None] = mapped_column( DateTime(timezone=True), nullable=True )
    
    returned_at: Mapped[datetime | None] = mapped_column( DateTime(timezone=True), nullable=True )
    
    employee = relationship("Employee", back_populates="assets")