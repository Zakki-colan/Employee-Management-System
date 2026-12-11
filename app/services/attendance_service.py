from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
from fastapi import HTTPException
from sqlalchemy import and_, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.models.attendance import Attendance
from app.models.employee import Employee
from app.services.email_service import send_email
INDIA_TZ = ZoneInfo("Asia/Kolkata")
SHIFT_START = time(9)
ABSENT_THRESHOLD_SECONDS = 2 * 60 * 60
LATE_THRESHOLD_SECONDS = 4 * 60 * 60 + 30 * 60
HALF_DAY_THRESHOLD_SECONDS = 7 * 60 * 60
AUTO_CHECKOUT_AFTER = timedelta(hours=7)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def local_now() -> datetime:
    return datetime.now(INDIA_TZ).replace(microsecond=0)


def as_utc(value: datetime | time, attendance_date: date | None = None) -> datetime:
    if isinstance(value, time):
        if attendance_date is None:
            raise ValueError("An attendance date is required for time values.")
        value = datetime.combine(attendance_date, value)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def format_duration(total_seconds: int) -> str:
    total_seconds = max(0, int(total_seconds))
    hours, remainder = divmod(total_seconds, 3600)
    minutes = remainder // 60
    return f"{hours}h {minutes:02d}m"


def calculate_attendance_status(
    check_in: datetime, working_seconds: int | None = None
) -> str:
    if working_seconds is not None and working_seconds < ABSENT_THRESHOLD_SECONDS:
        return "ABSENT"
    if working_seconds is not None and working_seconds < LATE_THRESHOLD_SECONDS:
        return "LATE"
    if working_seconds is not None and working_seconds < HALF_DAY_THRESHOLD_SECONDS:
        return "HALF_DAY"

    local_check_in = as_utc(check_in).astimezone(INDIA_TZ)
    if local_check_in.time().replace(tzinfo=None) > SHIFT_START:
        return "LATE"
    return "PRESENT"


def calculate_daily_attendance_status(working_seconds: int) -> str:
    if working_seconds < ABSENT_THRESHOLD_SECONDS:
        return "ABSENT"
    if working_seconds < LATE_THRESHOLD_SECONDS:
        return "LATE"
    if working_seconds < HALF_DAY_THRESHOLD_SECONDS:
        return "HALF_DAY"
    return "PRESENT"


def is_late_check_in(check_in: datetime) -> bool:
    local_check_in = as_utc(check_in).astimezone(INDIA_TZ)
    return local_check_in.time().replace(tzinfo=None) > SHIFT_START


def session_seconds(attendance: Attendance, now: datetime | None = None) -> int:
    check_in = as_utc(attendance.check_in, attendance.date)
    if attendance.check_out is not None:
        check_out = as_utc(attendance.check_out, attendance.date)
    else:
        check_out = as_utc(now or utc_now())
    seconds = int((check_out - check_in).total_seconds())
    return max(0, seconds)


def auto_checkout_attendances(db: Session, now: datetime | None = None) -> int:
    current_time = as_utc(now or utc_now())
    cutoff = current_time - AUTO_CHECKOUT_AFTER
    open_attendances = (
        db.query(Attendance)
        .filter(
            Attendance.check_out.is_(None),
            Attendance.check_in <= cutoff,
        )
        .with_for_update()
        .all()
    )

    for attendance in open_attendances:
        check_in_time = as_utc(attendance.check_in, attendance.date)
        attendance.check_out = check_in_time + AUTO_CHECKOUT_AFTER
        attendance.status = calculate_attendance_status(
            attendance.check_in, int(AUTO_CHECKOUT_AFTER.total_seconds())
        )

    if open_attendances:
        db.commit()

    return len(open_attendances)


def check_in(employee_id: int, db: Session):
    employee = (
        db.query(Employee)
        .filter(Employee.id == employee_id)
        .with_for_update()
        .first()
    )

    if not employee:
        raise HTTPException(status_code=404, detail="Employee Not Found")
    current_time = utc_now()
    today = current_time.astimezone(INDIA_TZ).date()

    open_attendance = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == employee_id,
            Attendance.check_out.is_(None),
        )
        .with_for_update()
        .first()
    )

    if open_attendance:
        raise HTTPException(
            status_code=400,
            detail="You are already checked in.",
        )

    attendance = Attendance(
        employee_id=employee_id,
        date=today,
        check_in=current_time,
        status=calculate_attendance_status(current_time),
    )

    try:
        db.add(attendance)
        db.commit()
        db.refresh(attendance)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail="You are already checked in.",
        )

    return attendance


def check_out(employee_id: int, db: Session):
    attendance = (
        db.query(Attendance)
        .filter(Attendance.employee_id == employee_id, Attendance.check_out.is_(None))
        .order_by(Attendance.id.desc())
        .with_for_update()
        .first()
    )

    if not attendance:
        raise HTTPException(status_code=404, detail="No active check-in found.")

    current_time = utc_now()

    check_in_time = as_utc(attendance.check_in, attendance.date)

    if current_time <= check_in_time:
        raise HTTPException(status_code=400, detail="Check-out must be after check-in.")

    attendance.check_out = min(
        current_time, check_in_time + AUTO_CHECKOUT_AFTER
    )
    attendance.status = calculate_attendance_status(
        attendance.check_in, session_seconds(attendance)
    )

    try:
        db.commit()
        db.refresh(attendance)
    except Exception:
        db.rollback()
        raise

    return attendance



def get_all_attendance(
    db: Session,
    employee_id: int | None = None,
    page: int = 1,
    page_size: int = 10
):
    query = db.query(Attendance)

    if employee_id is not None:
        query = query.filter(
            Attendance.employee_id == employee_id
        )

    attendances = (
        query
        .order_by(
            Attendance.date.desc(),
            Attendance.id.desc()
        )
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return attendances


def get_grouped_all_attendance(
    db: Session,
    employee_id: int | None = None,
    page: int = 1,
    page_size: int = 10,
):
    attendance_query = db.query(Attendance)
    if employee_id is not None:
        attendance_query = attendance_query.filter(
            Attendance.employee_id == employee_id
        )

    grouped_dates = (
        attendance_query.with_entities(Attendance.employee_id, Attendance.date)
        .distinct()
        .subquery()
    )
    total_days = db.query(func.count()).select_from(grouped_dates).scalar() or 0
    attendance_dates = (
        attendance_query.with_entities(Attendance.employee_id, Attendance.date)
        .distinct()
        .order_by(Attendance.date.desc(), Attendance.employee_id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )
    if not attendance_dates:
        return [], total_days

    sessions = (
        attendance_query.filter(
            or_(
                *[
                    and_(
                        Attendance.employee_id == group_employee_id,
                        Attendance.date == attendance_date,
                    )
                    for group_employee_id, attendance_date in attendance_dates
                ]
            )
        )
        .order_by(
            Attendance.date.desc(),
            Attendance.employee_id.desc(),
            Attendance.id.desc(),
        )
        .all()
    )
    sessions_by_date: dict[tuple[int, date], list[Attendance]] = {
        (group_employee_id, attendance_date): []
        for group_employee_id, attendance_date in attendance_dates
    }
    for session in sessions:
        sessions_by_date[(session.employee_id, session.date)].append(session)

    grouped_attendance = []
    for group_employee_id, attendance_date in attendance_dates:
        day_sessions = sessions_by_date[(group_employee_id, attendance_date)]
        grouped_attendance.append(
            {
                "id": day_sessions[0].id,
                "employee": day_sessions[0].employee,
                "date": attendance_date,
                "sessions": day_sessions,
                "total_working_hours": format_duration(
                    sum(session_seconds(session) for session in day_sessions)
                ),
                "attendance_status": calculate_daily_attendance_status(
                    sum(session_seconds(session) for session in day_sessions)
                ),
            }
        )
    return grouped_attendance, total_days


def get_grouped_employee_attendance(
    employee_id: int,
    db: Session,
    page: int = 1,
    page_size: int = 10,
):
    attendance_query = db.query(Attendance).filter(
        Attendance.employee_id == employee_id
    )
    total_days = (
        db.query(func.count(func.distinct(Attendance.date)))
        .filter(Attendance.employee_id == employee_id)
        .scalar()
        or 0
    )
    attendance_dates = [
        row[0]
        for row in attendance_query.with_entities(Attendance.date)
        .distinct()
        .order_by(Attendance.date.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    ]
    if not attendance_dates:
        return [], total_days

    sessions = (
        attendance_query.filter(Attendance.date.in_(attendance_dates))
        .order_by(Attendance.date.desc(), Attendance.id.desc())
        .all()
    )
    sessions_by_date: dict[date, list[Attendance]] = {
        attendance_date: [] for attendance_date in attendance_dates
    }
    for session in sessions:
        sessions_by_date[session.date].append(session)

    grouped_attendance = [
        {
            "id": sessions_by_date[attendance_date][0].id,
            "employee": sessions_by_date[attendance_date][0].employee,
            "date": attendance_date,
            "sessions": sessions_by_date[attendance_date],
            "total_working_hours": format_duration(
                sum(
                    session_seconds(session)
                    for session in sessions_by_date[attendance_date]
                )
            ),
            "attendance_status": calculate_daily_attendance_status(
                sum(
                    session_seconds(session)
                    for session in sessions_by_date[attendance_date]
                )
            ),
        }
        for attendance_date in attendance_dates
    ]
    return grouped_attendance, total_days


def get_attendance_by_date(attendance_date: date, db: Session):

    return db.query(Attendance).filter(Attendance.date == attendance_date).all()


def calculate_working_hours(attendance):
    total_seconds = session_seconds(attendance)
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60

    return {
        "hours": hours,
        "minutes": minutes,
        "total_seconds": total_seconds,
        "total_hours": round(total_seconds / 3600, 2),
        "working_hours": format_duration(total_seconds),
    }


def get_daily_attendance_summary(
    employee_id: int, attendance_date: date, db: Session, now: datetime | None = None
):
    attendances = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == employee_id,
            Attendance.date == attendance_date,
        )
        .order_by(Attendance.id.desc())
        .all()
    )

    now = now or local_now()
    sessions = []
    total_seconds = 0
    completed_sessions = 0
    ongoing_sessions = 0

    for index, attendance in enumerate(attendances, start=1):
        seconds = session_seconds(attendance, now)
        total_seconds += seconds
        if attendance.check_out is None:
            status = "IN_PROGRESS"
            ongoing_sessions += 1
        else:
            status = "COMPLETED"
            completed_sessions += 1

        check_in_local = as_utc(attendance.check_in, attendance.date).astimezone(
            INDIA_TZ
        )
        check_out_local = (
            as_utc(attendance.check_out, attendance.date).astimezone(INDIA_TZ)
            if attendance.check_out
            else None
        )
        sessions.append(
            {
                "session": index,
                "check_in": check_in_local.strftime("%H:%M:%S"),
                "check_out": check_out_local.strftime("%H:%M:%S")
                if check_out_local
                else None,
                "working_hours": format_duration(seconds),
                "status": status,
            }
        )

    return {
        "employee_id": employee_id,
        "employee": _employee_response(employee_id, db),
        "date": attendance_date.isoformat(),
        "sessions": sessions,
        "total_sessions": len(attendances),
        "completed_sessions": completed_sessions,
        "ongoing_sessions": ongoing_sessions,
        "total_working_hours": format_duration(total_seconds),
        "total_working_minutes": total_seconds // 60,
        "attendance_status": calculate_daily_attendance_status(total_seconds),
    }


def get_today_attendance_summary(
    employee_id: int, db: Session, now: datetime | None = None
):
    today = (now or local_now()).date()
    return get_daily_attendance_summary(employee_id, today, db, now)


def get_monthly_attendance_summary(
    employee_id: int,
    year: int,
    month: int,
    db: Session,
    now: datetime | None = None,
):

    if month < 1 or month > 12:
        raise HTTPException(status_code=400, detail="Month must be between 1 and 12.")

    start_date = date(year, month, 1)

    if month == 12:
        end_date = date(year + 1, 1, 1)
    else:
        end_date = date(year, month + 1, 1)

    attendances = (
        db.query(Attendance)
        .filter(
            Attendance.employee_id == employee_id,
            Attendance.date >= start_date,
            Attendance.date < end_date,
        )
        .order_by(Attendance.date.desc())
        .all()
    )

    now = now or utc_now()
    daily_totals: dict[date, int] = {}
    daily_session_counts: dict[date, int] = {}
    open_sessions = 0
    completed_sessions = 0
    for attendance in attendances:
        daily_totals.setdefault(attendance.date, 0)
        daily_session_counts.setdefault(attendance.date, 0)
        daily_session_counts[attendance.date] += 1
        if attendance.check_out is None:
            open_sessions += 1
        else:
            completed_sessions += 1
        daily_totals[attendance.date] += session_seconds(attendance, now)

    total_seconds = sum(daily_totals.values())
    daily_attendance = [
        {
            "date": day.isoformat(),
            "sessions": daily_session_counts[day],
            "working_hours": format_duration(seconds),
            "total_minutes": seconds // 60,
            "attendance_status": calculate_daily_attendance_status(seconds),
        }
        for day, seconds in sorted(daily_totals.items())
    ]

    return {
        "employee_id": employee_id,
        "employee": _employee_response(employee_id, db),
        "year": year,
        "month": month,
        "working_days": len(daily_totals),
        "total_sessions": len(attendances),
        "total_completed_sessions": completed_sessions,
        "completed_sessions": completed_sessions,
        "open_sessions": open_sessions,
        "ongoing_sessions": open_sessions,
        "total_working_hours": format_duration(total_seconds),
        "total_working_minutes": total_seconds // 60,
        "total_working_duration": format_duration(total_seconds),
        "daily_attendance": daily_attendance,
    }


def _employee_response(employee_id: int, db: Session) -> dict | None:
    employee = db.query(Employee).filter(Employee.id == employee_id).first()
    if employee is None:
        return None
    return {"id": employee.id, "name": employee.full_name}


def send_missing_attendance_reminders(db: Session) -> dict:
    today = local_now().date()
    sent = 0

    active_employees = (
        db.query(Employee)
        .filter(Employee.is_active.is_(True))
        .all()
    )

    for employee in active_employees:
        todays_attendance = (
            db.query(Attendance)
            .filter(
                Attendance.employee_id == employee.id,
                Attendance.date == today,
            )
            .order_by(Attendance.id.desc())
            .all()
        )

        if not todays_attendance:
            was_sent = send_email(
                employee.user.email,
                "Attendance Alert",
                (
                    f"Hello {employee.full_name},\n\n"
"You have not yet completed your check-in for today's attendance. "
"Please log in to the Employee Management System (EMS) and complete your check-in at your earliest convenience."
                ),
            )
        else:
            open_session = next(
                (row for row in todays_attendance if row.check_out is None),
                None,
            )
            if open_session is None:
                continue
            was_sent = send_email(
                employee.user.email,
                "Attendance reminder: check-out required",
                (
                    f"Hello {employee.full_name},\n\n"
                    "Your attendance check-in is still open. "
                    "Please complete your check-out in the EMS."
                ),
            )

        if was_sent:
            sent += 1

    return {"sent": sent}
