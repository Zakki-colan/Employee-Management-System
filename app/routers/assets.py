from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, status,Query
from sqlalchemy.orm import Session
from app.databased import get_db
from app.models.user import User
from app.dependencies.permissions import get_current_admin
from app.dependencies.auth import get_current_user
from app.schemas.asset import (AssetAssignment, AssetCreate, AssetUpdate, AssetResponse, AssetPaginatedResponse)
from app.services import asset_service
from app.utils.response import success_response

router = APIRouter()

@router.post("/")
def create_asset(data: AssetCreate, db: Annotated[Session, Depends(get_db)], admin: Annotated[User, Depends(get_current_admin)],):
    asste =asset_service.create_asset(data, db)
    asset_data = AssetResponse.model_validate(asste).model_dump(mode="json")
    return success_response(message=" Asset Created Successfully", data=asset_data, status_code=status.HTTP_201_CREATED)

@router.get("/")
def get_all_assets(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    result = asset_service.get_all_assets(
        db=db,
        page=page,
        page_size=page_size
    )

    asset_data = AssetPaginatedResponse.model_validate(result).model_dump(mode="json")

    return success_response(
        message="Assets retrieved successfully",
        data=asset_data,
        status_code=status.HTTP_200_OK,
    )


@router.get("/my")
def get_my_assets(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
    page: int = Query(1, ge=1),
    page_size: int = Query(10, ge=1, le=100),
):
    if current_user.employee is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Employee profile is not linked to this account",
        )

    assets = asset_service.get_my_asset(current_user.employee.id, db)
    total = len(assets)
    total_pages = (total + page_size - 1) // page_size
    start = (page - 1) * page_size
    asset_data = AssetPaginatedResponse.model_validate(
        {
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "next_page": page + 1 if page < total_pages else None,
            "previous_page": page - 1 if page > 1 else None,
            "items": assets[start : start + page_size],
        }
    ).model_dump(mode="json")

    return success_response(
        message="My assets retrieved successfully",
        data=asset_data,
        status_code=status.HTTP_200_OK,
    )
@router.get("/{asset_id}")
def get_asset_by_id(asset_id: int, db: Annotated[Session, Depends(get_db)], current_user: Annotated[User, Depends(get_current_user)]):
    asset = asset_service.get_asset_by_id(asset_id, db)
    
    role = current_user.role.strip().upper()
    
    if role not in {"ADMIN", "SUPER_ADMIN"}:
        if(
            current_user.employee is None
            or asset.employee_id != current_user.employee.id
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this asset",
            )
    
    asset_data = AssetResponse.model_validate(asset).model_dump(mode="json")
    
    return success_response(
        message="Asset Retrieved Successfully",
        data=asset_data,
        status_code=status.HTTP_200_OK,
    )
    
@router.put("/{asset_id}")
def update_assets(asset_id: int, data: AssetUpdate, db: Annotated[Session, Depends(get_db)], admin:Annotated[User, Depends(get_current_admin)],):
    asste = asset_service.update_asset(asset_id, data, db)
    asset_data = AssetResponse.model_validate(asste).model_dump(mode="json")
    
    return success_response(message="Assets Updated Successfully", data=asset_data, status_code=status.HTTP_200_OK,)

@router.patch("/{asset_id}/assign")
def assign_asset(asset_id: int, data:AssetAssignment, db: Annotated[Session, Depends(get_db)], admin:Annotated[User, Depends(get_current_admin)]):
    asset = asset_service.assign_asset(asset_id, data.employee_id, db)
    
    asset_data = AssetResponse.model_validate(asset).model_dump(mode="json")
    
    return success_response(message="Asset Assigned Successfully", data=asset_data, status_code=status.HTTP_200_OK,)

@router.patch("/{asset_id}/return")
def return_asset(asset_id: int, db: Annotated[Session, Depends(get_db)], admin: Annotated[User, Depends(get_current_admin)],):
    asset = asset_service.returned_asset(asset_id, db)
    
    asset_data = AssetResponse.model_validate(asset).model_dump(mode="json")
    
    return success_response(message="Asset Return Successfully!!", data=asset_data, status_code=status.HTTP_200_OK)

@router.delete("/{asset_id}")
def delete_asset(asset_id: int, db: Annotated[Session, Depends(get_db)], admin: Annotated[User, Depends(get_current_admin)],):
    asset_service.delete_asste(asset_id, db)
    
    return success_response( message="Asset Is Deleted Successfully", data={}, status_code=status.HTTP_200_OK)