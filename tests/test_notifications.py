from datetime import datetime

import pytest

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


@pytest.mark.parametrize(
    ("role", "can_send"),
    [
        ("SUPER_ADMIN", True),
        ("ADMIN", True),
        ("MANAGER", False),
        ("HR", False),
        ("PROJECT_COORDINATOR", False),
        ("EMPLOYEE", False),
    ],
)
def test_notification_roles_and_recipient_access(client, db_session, role, can_send):
    admin = create_user(db_session, "Sender", role="ADMIN")
    recipient = create_user(db_session, "Recipient", role=role)
    other = create_user(db_session, "Other", role=role)
    db_session.commit()

    payload = {
        "user_id": recipient.id,
        "title": "Announcement",
        "message": "Please check your inbox.",
        "notification_type": "ANNOUNCEMENT",
    }
    recipient_headers = authorization(recipient)
    other_headers = authorization(other)
    assert client.post(
        "/notifications/", headers=other_headers, json=payload
    ).status_code == (201 if can_send else 403)

    response = client.post(
        "/notifications/", headers=authorization(admin), json=payload
    )
    assert response.status_code == 201, response.text
    notification_id = response.json()["data"]["id"]
    path = f"/notifications/{notification_id}"

    for endpoint in ("/notifications/", "/notifications/unread"):
        inbox = client.get(endpoint, headers=recipient_headers)
        assert inbox.status_code == 200
        assert notification_id in {item["id"] for item in inbox.json()["data"]}
        other_inbox = client.get(endpoint, headers=other_headers)
        assert other_inbox.status_code == 200
        assert other_inbox.json()["data"] == []

    assert client.patch(path + "/read", headers=other_headers).status_code == 404
    assert client.delete(path, headers=other_headers).status_code == 404
    assert client.patch(path + "/read", headers=recipient_headers).status_code == 200
    unread = client.get("/notifications/unread", headers=recipient_headers)
    assert notification_id not in {item["id"] for item in unread.json()["data"]}
    assert client.delete(path, headers=recipient_headers).status_code == 200
