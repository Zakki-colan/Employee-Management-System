from datetime import date

import pytest
from fastapi import HTTPException

from app.models.holiday import Holiday
from app.models.notification import Notification
from app.models.user import User
from app.schemas.holiday import HolidayCreate, HolidayResponse, HolidayUpdate
from app.services.holiday_service import (
    create_holiday,
    get_all_holidays,
    get_holiday_by_id,
    update_holiday,
)
from app.utils.security import create_access_token


def _authorization_header(user: User) -> dict[str, str]:
    token = create_access_token({"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


def test_create_holiday_succeeds_for_new_date(db_session):
    holiday_date = date(2027, 8, 15)
    data = HolidayCreate(holiday_name="Independence Day", holiday_date=holiday_date)

    holiday = create_holiday(data, db_session)
    response = HolidayResponse.model_validate(holiday)

    assert response.holiday_name == "Independence Day"
    assert response.holiday_date == holiday_date


def test_create_holiday_notifies_all_active_users(client, db_session):
    employees = [
        User(
            username=f"employee-{index}",
            email=f"employee-{index}@example.com",
            hashed_password="test-hash",
            role="EMPLOYEE",
        )
        for index in range(2)
    ]
    inactive_employee = User(
        username="inactive-employee",
        email="inactive-employee@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
        is_active=False,
    )
    admin = User(
        username="holiday-admin",
        email="holiday-admin@example.com",
        hashed_password="test-hash",
        role="ADMIN",
    )
    hr_user = User(
        username="holiday-hr",
        email="holiday-hr@example.com",
        hashed_password="test-hash",
        role="HR",
    )
    super_admin = User(
        username="holiday-super-admin",
        email="holiday-super-admin@example.com",
        hashed_password="test-hash",
        role="SUPER_ADMIN",
    )
    active_users = [*employees, admin, hr_user, super_admin]
    db_session.add_all([*active_users, inactive_employee])
    db_session.commit()

    response = client.post(
        "/holidays/",
        headers=_authorization_header(admin),
        json={
            "holiday_name": "Founders Day",
            "holiday_date": "2027-08-15",
        },
    )

    assert response.status_code == 201
    notifications = db_session.query(Notification).all()
    assert {notification.user_id for notification in notifications} == {
        user.id for user in active_users
    }
    assert all(
        notification.notification_type == "HOLIDAY"
        and notification.message == "Founders Day is scheduled for 2027-08-15."
        and notification.is_read is False
        for notification in notifications
    )

    for user in active_users:
        inbox_response = client.get(
            "/notifications/",
            headers=_authorization_header(user),
        )
        assert inbox_response.status_code == 200
        inbox = inbox_response.json()["data"]
        assert len(inbox) == 1
        assert inbox[0]["notification_type"] == "HOLIDAY"
        assert inbox[0]["message"] == "Founders Day is scheduled for 2027-08-15."

    assert inactive_employee.id not in {
        notification.user_id for notification in notifications
    }


def test_holiday_name_rejects_numbers():
    with pytest.raises(ValueError, match="only letters and spaces"):
        HolidayCreate(holiday_name="Holiday 2027", holiday_date=date(2027, 8, 15))


def test_holiday_update_name_rejects_numbers():
    with pytest.raises(ValueError, match="only letters and spaces"):
        HolidayUpdate(holiday_name="Holiday 2027")


def test_create_holiday_rejects_existing_date(db_session):
    holiday_date = date(2027, 8, 15)
    db_session.add(Holiday(holiday_name="Existing Holiday", holiday_date=holiday_date))
    db_session.commit()
    data = HolidayCreate(holiday_name="Independence Day", holiday_date=holiday_date)

    with pytest.raises(HTTPException) as exc_info:
        create_holiday(data, db_session)

    assert exc_info.value.status_code == 400
    assert exc_info.value.detail == "A Holiday is Already exists on this Date"


def test_get_all_holidays_filters_by_year(db_session):
    db_session.add_all(
        [
            Holiday(holiday_name="Before Holiday", holiday_date=date(2026, 12, 31)),
            Holiday(holiday_name="Current Holiday", holiday_date=date(2027, 1, 1)),
            Holiday(holiday_name="After Holiday", holiday_date=date(2028, 1, 1)),
        ]
    )
    db_session.commit()

    holidays = get_all_holidays(db_session, year=2027)

    assert [holiday.holiday_name for holiday in holidays] == ["Current Holiday"]


def test_get_holiday_by_id_returns_holiday(db_session):
    holiday = Holiday(holiday_name="Existing Holiday", holiday_date=date(2027, 8, 15))
    db_session.add(holiday)
    db_session.commit()

    result = get_holiday_by_id(holiday.id, db_session)

    assert result.id == holiday.id
    assert result.holiday_name == "Existing Holiday"


def test_update_holiday_updates_all_provided_fields(db_session):
    holiday = Holiday(holiday_name="Existing Holiday", holiday_date=date(2027, 8, 15))
    db_session.add(holiday)
    db_session.commit()

    result = update_holiday(
        holiday.id,
        HolidayUpdate(holiday_name="Independence Day", holiday_date=date(2027, 8, 16)),
        db_session,
    )

    assert result.holiday_name == "Independence Day"
    assert result.holiday_date == date(2027, 8, 16)
