from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.databased import get_db
from app.dependencies.auth import get_current_user
from app.dependencies.permissions import get_current_admin
from app.models.user import User
from app.schemas.notification import NotificationCreate, NotificationResponse
from app.services import notification_service
from app.utils.response import success_response

router = APIRouter()


@router.post("/", status_code=status.HTTP_201_CREATED)
def create_notification(
    data: NotificationCreate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(get_current_admin)],
):
    notification = notification_service.create_notification(data, db)
    response = NotificationResponse.model_validate(notification)
    return success_response(
        message="Notification created successfully",
        data=response.model_dump(mode="json"),
        status_code=status.HTTP_201_CREATED,
    )


@router.get("/")
def get_my_notifications(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    notifications = notification_service.get_my_notifications(current_user.id, db)
    return success_response(
        message="Your Notifications Retrieved Successfully",
        data=[
            NotificationResponse.model_validate(notification).model_dump(mode="json")
            for notification in notifications
        ],
    )


@router.get("/unread")
def get_unread_notifications(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    notifications = notification_service.get_unread_notifications(current_user.id, db)
    return success_response(
        message=" Unread Notification Retrieved Successflly",
        data=[
            NotificationResponse.model_validate(notification).model_dump(mode="json")
            for notification in notifications
        ],
    )


@router.patch("/{notification_id}/read")
def mark_notification_as_read(
    notification_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    notification = notification_service.mark_notification_as_read(
        notification_id, current_user.id, db
    )
    response = NotificationResponse.model_validate(notification)
    return success_response(
        message=" Your Notification marked as read successfully",
        data=response.model_dump(mode="json"),
    )


@router.delete("/{notification_id}")
def delete_notification(
    notification_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
):
    result = notification_service.delete_notification(
        notification_id, current_user.id, db
    )
    return success_response(message=result["message"])
