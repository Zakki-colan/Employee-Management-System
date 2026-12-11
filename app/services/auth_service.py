from datetime import datetime, timedelta, timezone
import logging
from math import ceil
from os import getenv
from urllib.parse import urlencode
from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session
from app.models.leave import Leave
from app.models.password_reset_token import PasswordResetToken
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import UserAccountUpdate, UserLogin, UserRegister
from app.utils.security import (
    create_access_token,
    create_password_reset_token,
    create_refresh_token,
    get_refresh_token_expiry,
    hash_password,
    hash_password_reset_token,
    hash_refresh_token,
    verify_password,
)
from app.services.email_service import (
    render_password_reset_email,
    send_account_created_email,
    send_email,
)

_MAX_FAILED_LOGIN_ATTEMPTS = 3
_LOGIN_LOCKOUT_DURATION = timedelta(minutes=3)
logger = logging.getLogger(__name__)


def register_user(data: UserRegister, db: Session, actor: User):
    if data.role != "EMPLOYEE" and actor.role.upper() != "SUPER_ADMIN":
        raise HTTPException(
            status_code=403,
            detail="Only a Super Admin can register a user with this role",
        )

    return _create_user(data, data.role, db)


def create_admin_account(data: UserRegister, db: Session):
    return _create_user(data, "ADMIN", db)


def _create_user(data: UserRegister, role: str, db: Session) -> User:
    existing_user = (
        db.query(User)
        .filter((User.email == data.email) | (User.username == data.username))
        .first()
    )
    if existing_user:
        raise HTTPException(
            status_code=400, detail="The Username or email already exists"
        )

    user = User(
        username=data.username,
        email=data.email,
        hashed_password=hash_password(data.password),
        role=role,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    send_account_created_email(
        to_email=user.email,
        username=user.username,
        role=role,
        password=data.password,
    )

    return user


def update_user_account(
    user_id: int,
    data: UserAccountUpdate,
    db: Session,
    actor: User,
):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    if user.role.upper() == "SUPER_ADMIN" and actor.id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A Super Admin account cannot be modified by another account",
        )

    update_data = data.model_dump(exclude_unset=True)
    if update_data.get("is_active") is False and actor.id == user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account",
        )

    if "username" in update_data:
        existing_user = (
            db.query(User)
            .filter(
                User.username == update_data["username"],
                User.id != user_id,
            )
            .first()
        )
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Username already exists",
            )

    if "email" in update_data:
        existing_user = (
            db.query(User)
            .filter(
                User.email == update_data["email"],
                User.id != user_id,
            )
            .first()
        )
        if existing_user:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST, detail="Email already exists"
            )

    password = update_data.pop("password", None)
    if password is not None:
        user.hashed_password = hash_password(password)

    for key, value in update_data.items():
        setattr(user, key, value)

    db.commit()
    db.refresh(user)
    return user


def delete_user_account(user_id: int, db: Session, actor: User):
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    if actor.id == user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own account",
        )

    if user.role.upper() == "SUPER_ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="A Super Admin account cannot be deleted",
        )

    if user.employee:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Delete the linked employee profile before deleting this user",
        )

    has_approved_leaves = (
        db.query(Leave.id).filter(Leave.approved_by == user_id).first()
    )
    if has_approved_leaves:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This user is the approver for leave requests and cannot be deleted",
        )

    db.delete(user)
    db.commit()
    return {"message": "User deleted successfully"}


def update_user_role(user_id: int, new_role: str, db: Session, actor: User):
    if actor.role.upper() != "SUPER_ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Super Admin can manage user roles",
        )

    valid_roles = {
        "EMPLOYEE",
        "ADMIN",
        "SUPER_ADMIN",
        "MANAGER",
        "HR",
        "PROJECT_COORDINATOR",
    }
    normalized_role = new_role.strip().upper()
    if normalized_role not in valid_roles:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid user role"
        )

    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        )

    if normalized_role == "SUPER_ADMIN" and actor.id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the Super Admin can hold the SUPER_ADMIN role",
        )

    if user.role.upper() == "SUPER_ADMIN" and actor.id != user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Another Super Admin cannot be modified by this account",
        )
    if user.id == actor.id and normalized_role != "SUPER_ADMIN":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own Super Admin role",
        )

    user.role = normalized_role
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(user)
    return user


def login_user(data: UserLogin, db: Session):
    identifier = data.email.strip().casefold()

    user = (
        db.query(User)
        .filter(
            or_(
                func.lower(User.email) == identifier,
                func.lower(User.username) == identifier,
            )
        )
        .first()
    )

    if not user:
        raise HTTPException(status_code=401, detail="Invalid email or password")

    now = datetime.now(timezone.utc)

    if user.locked_until is not None:
        locked_until = user.locked_until

        if locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)

        if locked_until > now:
            remaining_seconds = max(1, ceil((locked_until - now).total_seconds()))
            remaining_minutes = (remaining_seconds + 59) // 60

            raise HTTPException(
                status_code=423,
                detail={
                    "message": "Account temporarily locked",
                    "retry_after_seconds": remaining_seconds,
                    "retry_after_minutes": remaining_minutes,
                    "locked_until": locked_until.isoformat(),
                },
            )

        user.failed_login_attempts = 0
        user.locked_until = None

    if not verify_password(data.password, user.hashed_password):
        user.failed_login_attempts += 1
        is_locked = (
            user.failed_login_attempts >= _MAX_FAILED_LOGIN_ATTEMPTS
        )
        if is_locked:
            locked_until = now + _LOGIN_LOCKOUT_DURATION
            user.locked_until = locked_until

        try:
            db.commit()
        except Exception:
            db.rollback()
            raise

        if is_locked:
            retry_after_seconds = int(_LOGIN_LOCKOUT_DURATION.total_seconds())
            raise HTTPException(
                status_code=423,
                detail={
                    "message": "Too many failed login attempts. Account locked.",
                    "retry_after_seconds": retry_after_seconds,
                    "retry_after_minutes": (retry_after_seconds + 59) // 60,
                    "locked_until": locked_until.isoformat(),
                },
            )

        raise HTTPException(
            status_code=401,
            detail="Invalid email or password",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=403,
            detail="Your Account is InActive",
        )

    try:
        user.failed_login_attempts = 0
        user.locked_until = None
        tokens = generate_token_pair(user, db)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "role": user.role,
        },
        **tokens,
    }


def save_refresh_token(user_id: int, token: str, db: Session):
    refresh_token = RefreshToken(
        user_id=user_id,
        token_hash=hash_refresh_token(token),
        expires_at=get_refresh_token_expiry(),
    )

    db.add(refresh_token)
    db.flush()

    return refresh_token


def generate_token_pair(user: User, db: Session):

    access_token = create_access_token(data={"sub": str(user.id)})
    refresh_token = create_refresh_token()
    save_refresh_token(user_id=user.id, token=refresh_token, db=db)

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
    }


def refresh_access_token(token: str, db: Session):

    token_hash = hash_refresh_token(token)
    stored_token = (
        db.query(RefreshToken)
        .filter(RefreshToken.token_hash == token_hash)
        .with_for_update()
        .first()
    )

    if not stored_token:
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    now = datetime.now(timezone.utc)

    if stored_token.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Refresh token has been revoked")
    expires_at = stored_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=401, detail="Refresh token has expired")
    user = db.query(User).filter(User.id == stored_token.user_id).first()

    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User account is unavailable")

    stored_token.revoked_at = now

    new_tokens = generate_token_pair(user, db)

    db.commit()

    return new_tokens


def logout_user(token: str, db: Session):
    token_hash = hash_refresh_token(token)
    stored_token = (
        db.query(RefreshToken)
        .filter(RefreshToken.token_hash == token_hash)
        .with_for_update()
        .first()
    )

    if not stored_token:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    if stored_token.revoked_at is not None:
        raise HTTPException(status_code=401, detail="Refresh token already revoked")
    stored_token.revoked_at = datetime.now(timezone.utc)

    db.commit()

    return {"message": "Logout successful"}


def request_password_reset(email: str, db: Session) -> None:
    user = db.query(User).filter(func.lower(User.email) == email.strip().casefold()).first()
    if not user or not user.is_active:
        return

    token = create_password_reset_token()
    reset_token = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_password_reset_token(token),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5),
    )
    db.add(reset_token)
    db.commit()

    reset_url = (
        f"{getenv('PASSWORD_RESET_URL', 'http://localhost:5173/reset-password')}?"
        f"{urlencode({'token': token, 'user_id': user.id})}"
    )
    text_body, html_body = render_password_reset_email(
        username=user.username,
        reset_url=reset_url,
    )
    was_sent = send_email(
        user.email,
        "Reset your EMS password",
        text_body,
        html_body=html_body,
    )
    if not was_sent:
        logger.error(
            "Password reset email delivery failed for user_id=%s",
            user.id,
        )


def reset_password(token: str, user_id: int, new_password: str, db: Session) -> dict:
    token_hash = hash_password_reset_token(token)
    stored_token = (
        db.query(PasswordResetToken)
        .filter(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.user_id == user_id,
        )
        .with_for_update()
        .first()
    )
    if not stored_token:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired password reset token",
        )

    now = datetime.now(timezone.utc)
    if stored_token.used_at is not None:
        raise HTTPException(status_code=400, detail="Password reset token has been used")

    expires_at = stored_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise HTTPException(status_code=400, detail="Password reset token has expired")

    user = db.get(User, user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=400, detail="User account is unavailable")

    stored_token.used_at = now
    (
        db.query(RefreshToken)
        .filter(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
        .update({RefreshToken.revoked_at: now}, synchronize_session=False)
    )
    user.hashed_password = hash_password(new_password)
    try:
        db.commit()
    except Exception:
        db.rollback()
        raise
    db.refresh(user)
    return {"message": "Password reset successful"}
