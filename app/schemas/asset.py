from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from pydantic import BaseModel, ConfigDict, Field, model_validator

class AssetType(str, Enum):
    LAPTOP = "LAPTOP"
    DESKTOP = "DESKTOP"
    MOBILE = "MOBILE"
    TABLET = "TABLET"
    MONITOR = "MONITOR"
    KEYBOARD = "KEYBOARD"
    MOUSE = "MOUSE"
    HEADSET = "HEADSET"
    OTHER = "OTHER"
    
class AssetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    
    asset_name: str = Field(min_length=2, max_length=100)
    asset_type: AssetType
    serial_number: str = Field(min_length=2, max_length=100)
    purchase_date: date
    purchase_price: Decimal = Field(gt=0)
    description: str | None = None
    
    @model_validator(mode="after")
    def validate_asste(self):
        self.asset_name = self.asset_name.strip()
        self.serial_number = self.serial_number.strip().upper()
        
        if not self.asset_name:
            raise ValueError("Assets Name can't be empty")
        
        if not self.serial_number:
            raise ValueError("Serial Number can't be empty")
        
        return self
    
class AssetUpdate(AssetCreate):
    pass

class AssetAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    
    employee_id: int = Field(gt=0)


class AssetEmployeeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str = Field(validation_alias="full_name")


class AssetResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    
    id: int
    asset_name: str
    asset_type:str
    serial_number:str
    # purchase_date: date
    # purchase_price: Decimal
    description: str | None
    status: str
    employee: AssetEmployeeResponse | None
    assigned_at: datetime | None
    returned_at: datetime | None
class AssetPaginatedResponse(BaseModel):
    total: int
    page: int
    page_size: int
    total_pages: int
    next_page: int | None
    previous_page: int | None
    items: list[AssetResponse]