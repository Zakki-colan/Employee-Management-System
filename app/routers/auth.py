from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.databased import get_db
from app.dependencies.permissions import get_current_admin, get_current_super_admin
from app.models.user import User
from app.schemas.auth import (
    # ForgotPasswordRequest,
    LogoutRequest,
    RefreshTokenRequest,
    # ResetPasswordRequest,
    UserLogin,
    UserRegister,
    UserRoleUpdate,
    UserResponse,
)
from app.services.auth_service import (
    login_user,
    logout_user,
    refresh_access_token,
    register_user,
    update_user_role as change_user_role,
    request_password_reset,
    reset_password,
)
from app.utils.response import success_response

router = APIRouter()


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(
    data: UserRegister,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    user = register_user(data, db, admin)
    return success_response(
        message="User registered successfully",
        status_code=status.HTTP_201_CREATED,
        data=UserResponse.model_validate(user).model_dump(mode="json"),
    )


@router.patch("/users/{user_id}/role")
def update_user_role_endpoint(
    user_id: int,
    data: UserRoleUpdate,
    db: Annotated[Session, Depends(get_db)],
    super_admin: Annotated[User, Depends(get_current_super_admin)],
):
    user = change_user_role(user_id, data.role, db, super_admin)
    return success_response(
        message="User role updated successfully",
        status_code=status.HTTP_200_OK,
        data=UserResponse.model_validate(user).model_dump(mode="json"),
    )


@router.post("/login")
def login(data: UserLogin, db: Annotated[Session, Depends(get_db)]):
    token_data = login_user(data, db)

    return success_response(
        message="Login successful", status_code=status.HTTP_200_OK, data=token_data
    )


@router.post("/refresh")
def refresh_token(data: RefreshTokenRequest, db: Annotated[Session, Depends(get_db)]):

    tokens = refresh_access_token(data.refresh_token, db)

    return success_response(
        message="Token refreshed successfully",
        status_code=status.HTTP_200_OK,
        data=tokens,
    )


@router.post("/logout")
def logout(data: LogoutRequest, db: Annotated[Session, Depends(get_db)]):

    result = logout_user(data.refresh_token, db)

    return success_response(
        message=result["message"], status_code=status.HTTP_200_OK, data={}
    )


# @router.post("/forgot-password")
# def forgot_password(
#     data: ForgotPasswordRequest,
#     db: Annotated[Session, Depends(get_db)],
# ):
#     request_password_reset(str(data.email), db)
#     return success_response(
#         message="If your account exists, a password reset email has been sent",
#         status_code=status.HTTP_200_OK,
#         data={},
#     )


# @router.post("/reset-password")
# def reset_password_endpoint(
#     data: ResetPasswordRequest,
#     db: Annotated[Session, Depends(get_db)],
# ):
#     result = reset_password(data.token, data.password, db)
#     return success_response(
#         message=result["message"],
#         status_code=status.HTTP_200_OK,
#         data={},
#     )
