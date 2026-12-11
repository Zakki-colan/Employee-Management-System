from datetime import date, datetime, timedelta, timezone
from app.models.attendance import Attendance
from app.models.department import Department
from app.models.employee import Employee
from app.models.user import User
from app.services.attendance_service import get_all_attendance


def test_attendance_check_in(client):
    response = client.post("/attendance/check-in")

    assert response.status_code in [200, 201, 401, 403]


def test_get_my_attendance(client):
    response = client.get("/attendance/my-attendance")

    assert response.status_code in [200, 401, 403]


def test_get_all_attendance_can_filter_by_employee(db_session):
    department = Department(name="Engineering")
    first_user = User(
        username="first-employee",
        email="first-employee@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    second_user = User(
        username="second-employee",
        email="second-employee@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    db_session.add_all([department, first_user, second_user])
    db_session.flush()

    first_employee = Employee(
        full_name="First Employee",
        phone="9876543210",
        hire_date=date(2026, 1, 1),
        position="Developer",
        salary=50000,
        department_id=department.id,
        user_id=first_user.id,
    )
    second_employee = Employee(
        full_name="Second Employee",
        phone="9876543211",
        hire_date=date(2026, 1, 1),
        position="Developer",
        salary=50000,
        department_id=department.id,
        user_id=second_user.id,
    )
    db_session.add_all([first_employee, second_employee])
    db_session.flush()

    db_session.add_all(
        [
            Attendance(
                employee_id=first_employee.id,
                date=date(2026, 1, 2),
                check_in=datetime(2026, 1, 2, 9, tzinfo=timezone.utc),
                status="PRESENT",
            ),
            Attendance(
                employee_id=second_employee.id,
                date=date(2026, 1, 2),
                check_in=datetime(2026, 1, 2, 9, tzinfo=timezone.utc),
                status="PRESENT",
            ),
        ]
    )
    db_session.commit()

    attendances = get_all_attendance(db_session, employee_id=first_employee.id)

    assert len(attendances) == 1
    assert attendances[0].employee_id == first_employee.id


def test_format_duration_uses_exact_seconds():
    from app.services.attendance_service import format_duration

    assert format_duration(80 * 60) == "1h 20m"
    assert format_duration(70 * 60) == "1h 10m"
    assert format_duration(8 * 3600) == "8h 00m"


def test_session_seconds_are_added_as_integer_seconds():
    from datetime import datetime, timezone

    from app.models.attendance import Attendance
    from app.services.attendance_service import session_seconds

    attendance = Attendance(
        employee_id=1,
        date=datetime(2026, 11, 23).date(),
        check_in=datetime(2026, 11, 23, 9, 0, tzinfo=timezone.utc),
        check_out=datetime(2026, 11, 23, 12, 20, tzinfo=timezone.utc),
    )

    assert session_seconds(attendance) == 3 * 3600 + 20 * 60


def test_attendance_summaries_omit_decimal_hours(db_session):
    from app.services.attendance_service import (
        get_daily_attendance_summary,
        get_monthly_attendance_summary,
    )

    daily_summary = get_daily_attendance_summary(
        employee_id=1,
        attendance_date=date(2026, 1, 2),
        db=db_session,
    )
    monthly_summary = get_monthly_attendance_summary(
        employee_id=1,
        year=2026,
        month=1,
        db=db_session,
    )

    assert daily_summary["employee_id"] == 1
    assert monthly_summary["employee_id"] == 1
    assert "total_hours_decimal" not in daily_summary
    assert "total_hours_decimal" not in monthly_summary


def test_attendance_status_uses_local_check_in_time_and_work_duration():
    from app.services.attendance_service import (
        calculate_attendance_status,
        calculate_daily_attendance_status,
    )

    assert (
        calculate_attendance_status(datetime(2026, 1, 2, 3, 30, tzinfo=timezone.utc))
        == "PRESENT"
    )
    assert (
        calculate_attendance_status(datetime(2026, 1, 2, 3, 31, tzinfo=timezone.utc))
        == "LATE"
    )
    assert (
        calculate_attendance_status(
            datetime(2026, 1, 2, 3, 31, tzinfo=timezone.utc),
            working_seconds=2 * 3600 - 1,
        )
        == "ABSENT"
    )
    assert (
        calculate_attendance_status(
            datetime(2026, 1, 2, 3, 31, tzinfo=timezone.utc),
            working_seconds=4 * 3600 + 29 * 60,
        )
        == "LATE"
    )
    assert (
        calculate_attendance_status(
            datetime(2026, 1, 2, 3, 31, tzinfo=timezone.utc),
            working_seconds=4 * 3600 + 30 * 60,
        )
        == "HALF_DAY"
    )
    assert calculate_daily_attendance_status(7 * 3600) == "PRESENT"


def test_check_in_and_check_out_update_stored_attendance_status(
    db_session, monkeypatch
):
    from app.services import attendance_service

    department = Department(name="Attendance")
    user = User(
        username="attendance-status-employee",
        email="attendance-status-employee@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    db_session.add_all([department, user])
    db_session.flush()

    employee = Employee(
        full_name="Attendance Status Employee",
        phone="9876543212",
        hire_date=date(2026, 1, 1),
        position="Developer",
        salary=50000,
        department_id=department.id,
        user_id=user.id,
    )
    db_session.add(employee)
    db_session.commit()

    check_in_time = datetime(2026, 1, 2, 3, 31, tzinfo=timezone.utc)
    monkeypatch.setattr(attendance_service, "utc_now", lambda: check_in_time)

    attendance = attendance_service.check_in(employee.id, db_session)
    assert attendance.status == "LATE"

    check_out_time = check_in_time + timedelta(hours=3, minutes=59)
    monkeypatch.setattr(attendance_service, "utc_now", lambda: check_out_time)

    attendance = attendance_service.check_out(employee.id, db_session)
    assert attendance.status == "LATE"
    summary = attendance_service.get_daily_attendance_summary(
        employee.id, date(2026, 1, 2), db_session, check_out_time
    )
    assert summary["attendance_status"] == "LATE"
    assert "formatted_working_duration" not in summary

    second_check_in_time = check_out_time + timedelta(minutes=30)
    monkeypatch.setattr(attendance_service, "utc_now", lambda: second_check_in_time)
    second_attendance = attendance_service.check_in(employee.id, db_session)
    assert second_attendance.id != attendance.id

    second_check_out_time = second_check_in_time + timedelta(hours=4, minutes=1)
    monkeypatch.setattr(attendance_service, "utc_now", lambda: second_check_out_time)
    attendance_service.check_out(employee.id, db_session)

    summary = attendance_service.get_daily_attendance_summary(
        employee.id, date(2026, 1, 2), db_session, second_check_out_time
    )
    assert summary["total_sessions"] == 2
    assert summary["completed_sessions"] == 2
    assert summary["ongoing_sessions"] == 0
    assert summary["attendance_status"] == "PRESENT"


def test_auto_checkout_completes_session_after_seven_hours(db_session):
    from app.services import attendance_service

    department = Department(name="Auto Checkout")
    user = User(
        username="auto-checkout-employee",
        email="auto-checkout-employee@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    db_session.add_all([department, user])
    db_session.flush()

    employee = Employee(
        full_name="Auto Checkout Employee",
        phone="9876543213",
        hire_date=date(2026, 1, 1),
        position="Developer",
        salary=50000,
        department_id=department.id,
        user_id=user.id,
    )
    check_in_time = datetime(2026, 1, 2, 3, 30, tzinfo=timezone.utc)
    attendance = Attendance(
        employee=employee,
        date=date(2026, 1, 2),
        check_in=check_in_time,
        status="PRESENT",
    )
    db_session.add(attendance)
    db_session.commit()

    assert (
        attendance_service.auto_checkout_attendances(
            db_session, check_in_time + timedelta(hours=7) - timedelta(seconds=1)
        )
        == 0
    )
    assert attendance.check_out is None

    auto_checkout_time = check_in_time + timedelta(hours=7)
    assert (
        attendance_service.auto_checkout_attendances(db_session, auto_checkout_time)
        == 1
    )
    assert attendance.check_out is not None
    assert (
        attendance_service.as_utc(attendance.check_out, attendance.date)
        == auto_checkout_time
    )

    summary = attendance_service.get_daily_attendance_summary(
        employee.id, date(2026, 1, 2), db_session, auto_checkout_time
    )
    assert summary["sessions"][0]["working_hours"] == "7h 00m"
    assert summary["sessions"][0]["check_out"] == "16:00:00"
    assert summary["sessions"][0]["status"] == "COMPLETED"
    assert summary["completed_sessions"] == 1
    assert summary["ongoing_sessions"] == 0
    assert (
        attendance_service.auto_checkout_attendances(db_session, auto_checkout_time)
        == 0
    )
