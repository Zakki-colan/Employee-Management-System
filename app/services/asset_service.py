from datetime import datetime, timezone
from fastapi import HTTPException
from sqlalchemy.orm import Session
from app.models.asset import Asset
from app.models.employee import Employee
from app.schemas.asset import AssetCreate,AssetUpdate
from app.services.email_service import send_email

def get_asset_by_id(asset_id: int, db: Session):
    asset = db.query(Asset).filter(Asset.id == asset_id).first()
    
    if not asset:
        raise HTTPException(status_code=404, detail="Asset Not Found")
    
    return asset


def get_all_assets(
    db: Session,
    page: int = 1,
    page_size: int = 15
):
    asset_query = (
        db.query(Asset)
        .order_by(Asset.id)
    )

    total = asset_query.count()
    total_pages = (total + page_size - 1) // page_size
    assets = asset_query.offset((page - 1) * page_size).limit(page_size).all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "next_page": page + 1 if page < total_pages else None,
        "previous_page": (
            min(page - 1, total_pages) if page > 1 and total_pages else None
        ),
        "items": assets,
    }


def get_my_asset(employee_id: int, db: Session):
    return db.query(Asset).filter(Asset.employee_id == employee_id).order_by(Asset.id).all()

def create_asset(data: AssetCreate, db:Session):
    existing_asset = ( db.query(Asset).filter(Asset.serial_number == data.serial_number).first())
    
    if existing_asset:
        raise HTTPException(status_code=400, detail="Asste Serial Number is already Exists",)
    
    asset = Asset(
        asset_name = data.asset_name,
        asset_type = data.asset_type.value,
        serial_number = data.serial_number,
        purchase_date=data.purchase_date,
        purchase_price=data.purchase_price,
        description = data.description,
        status = "AVAILABLE",
    )
    
    try:
        db.add(asset)
        db.commit()
        db.refresh(asset)
    except Exception:
        db.rollback()
        raise
    
    return asset

def update_asset(asset_id: int, data:AssetUpdate, db:Session):
    asset = get_asset_by_id(asset_id, db)
    
    existing_asset = (db.query(Asset).filter(Asset.serial_number == data.serial_number, Asset.id != asset_id ).first())
    
    if existing_asset:
        raise HTTPException( status_code=400, detail="Asset Serial Number is already exists")
    
    asset.asset_name = data.asset_name
    asset.asset_type = data.asset_type.value
    asset.serial_number = data.serial_number
    # asset.purchase_date = data.purchase_date
    # asset.purchase_price = data.purchase_price
    asset.description = data.description
    asset.asset_type = data.asset_type.value
    
    try:
        db.commit()
        db.refresh(asset)
        
    except Exception:
        db.rollback()
        raise
    
    return asset

def assign_asset(asset_id: int, employee_id: int, db:Session):
    asset = get_asset_by_id(asset_id, db)
    
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    
    if not employee:
        raise HTTPException(status_code=404, detail="This Employee is not Found")
    
    if asset.status != "AVAILABLE" or asset.employee_id is not None:
        raise HTTPException(status_code=400, detail="Assets is not available for the assignment")
    
    asset.employee_id = employee_id
    asset.status = "ASSIGNED"
    asset.assigned_at = datetime.now(timezone.utc)
    asset.returned_at = None
    
    try:
        db.commit()
        db.refresh(asset)
    except Exception:
        db.rollback()
        raise

    send_email(
        employee.user.email,
        "New Asset Assigned to You",
        (
            f"Hello {employee.full_name},\n\n"
            f"{asset.asset_name} ({asset.serial_number}) has been "
            "assigned to you."
        ),
    )
    return asset

def returned_asset(asset_id: int, db: Session):
    asset = get_asset_by_id(asset_id, db)
    
    if asset.status != "ASSIGNED" or asset.employee_id is None:
        raise HTTPException(status_code=400, detail="This asset is not currently assigned to anyone!!")

    employee = asset.employee
    
    asset.employee_id = None
    asset.status = "AVAILABLE"
    asset.returned_at = datetime.now(timezone.utc)
    
    try:
        db.commit()
        db.refresh(asset)
        
    except Exception:
        db.rollback()
        raise

    if employee:
        send_email(
            employee.user.email,
            "Asset returned",
            (
                f"Hello {employee.full_name},\n\n"
                f"{asset.asset_name} ({asset.serial_number}) has been "
                "returned successfully."
            ),
        )
    
    return asset

def delete_asste(asset_id: int, db:Session):
    asset = get_asset_by_id(asset_id, db)
    
    if asset.employee_id is not None:
        raise HTTPException(status_code=400, detail="Return The Assets Before deleting it",)
    
    try:
        db.delete(asset)
        db.commit()
        
    except Exception:
        db.rollback()
        raise
    
    return {"message": "Asset Deleted Successfully"}