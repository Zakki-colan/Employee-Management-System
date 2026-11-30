from datetime import datetime

from app.models.notification import Notification
from tests.test_api_regressions import authorization, create_user


def test_notification_inbox_and_unread_order_match_for_tied_timestamps(
    client, db_session
):
    admin = create_user(db_session, "NotificationAdmin", role="ADMIN")
    recipient = create_user(db_session, "NotificationRecipient")
    db_session.commit()

    notification_ids = []
    for title in ("First announcement", "Second announcement"):
        response = client.post(
            "/notifications/",
            headers=authorization(admin),
            json={
                "user_id": recipient.id,
                "title": title,
                "message": "Please check your inbox.",
                "notification_type": "ANNOUNCEMENT",
            },
        )
        assert response.status_code == 201, response.text
        notification_ids.append(response.json()["data"]["id"])

    for notification_id in notification_ids:
        db_session.get(Notification, notification_id).created_at = datetime(
            2026, 11, 30
        )
    db_session.commit()

    headers = authorization(recipient)
    expected_ids = list(reversed(notification_ids))
    for endpoint in ("/notifications/", "/notifications/unread"):
        response = client.get(endpoint, headers=headers)
        assert response.status_code == 200, response.text
        assert [item["id"] for item in response.json()["data"]] == expected_ids
