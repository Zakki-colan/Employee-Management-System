from fastapi import HTTPException
from sqlalchemy.orm import Query, Session

from app.models.notification import Notification
from app.models.user import User
from app.schemas.notification import NotificationCreate


def create_notification(data: NotificationCreate, db: Session) -> Notification:
    recipient = db.query(User).filter(User.id == data.user_id).first()
    if recipient is None:
        raise HTTPException(status_code=404, detail="Notification Recipient Not Found")

    notification = Notification(
        user_id=data.user_id,
        title=data.title,
        message=data.message,
        notification_type=data.notification_type,
        is_read=False,
    )

    try:
        db.add(notification)
        db.commit()
        db.refresh(notification)
    except Exception:
        db.rollback()
        raise

    return notification


def _inbox_query(user_id: int, db: Session) -> Query[Notification]:
    return (
        db.query(Notification)
        .filter(Notification.user_id == user_id)
        .order_by(Notification.created_at.desc(), Notification.id.desc())
    )


def get_my_notifications(user_id: int, db: Session) -> list[Notification]:
    return _inbox_query(user_id, db).all()


def get_unread_notifications(user_id: int, db: Session) -> list[Notification]:
    return _inbox_query(user_id, db).filter(Notification.is_read.is_(False)).all()


def _get_recipient_notification(
    notification_id: int, user_id: int, db: Session
) -> Notification:
    notification = (
        db.query(Notification)
        .filter(Notification.id == notification_id, Notification.user_id == user_id)
        .first()
    )
    if notification is None:
        raise HTTPException(status_code=404, detail="Notification Not Found")
    return notification


def mark_notification_as_read(
    notification_id: int, user_id: int, db: Session
) -> Notification:
    notification = _get_recipient_notification(notification_id, user_id, db)
    notification.is_read = True

    try:
        db.commit()
        db.refresh(notification)
    except Exception:
        db.rollback()
        raise

    return notification


def delete_notification(
    notification_id: int, user_id: int, db: Session
) -> dict[str, str]:
    notification = _get_recipient_notification(notification_id, user_id, db)

    try:
        db.delete(notification)
        db.commit()
    except Exception:
        db.rollback()
        raise

    return {"message": "Notification Deleted Successfully"}
