from datetime import date

from app.models import Department, Employee, User
from app.services import employee_document_service
from app.utils.security import create_access_token


def _authorization_header(user: User) -> dict[str, str]:
    token = create_access_token({"sub": str(user.id)})
    return {"Authorization": f"Bearer {token}"}


def test_employee_can_upload_document_to_own_profile_only(
    client, db_session, monkeypatch, tmp_path
):
    monkeypatch.setattr(employee_document_service, "UPLOAD_FOLDER", str(tmp_path))

    department = Department(name="Self Service Documents")
    employee_user = User(
        username="document-owner",
        email="document-owner@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    other_user = User(
        username="other-document-owner",
        email="other-document-owner@example.com",
        hashed_password="test-hash",
        role="EMPLOYEE",
    )
    db_session.add_all([department, employee_user, other_user])
    db_session.flush()

    employee = Employee(
        full_name="Document Owner",
        phone="9876543201",
        hire_date=date(2026, 1, 1),
        position="Junior",
        salary=50000,
        department_id=department.id,
        user_id=employee_user.id,
    )
    other_employee = Employee(
        full_name="Other Document Owner",
        phone="9876543202",
        hire_date=date(2026, 1, 1),
        position="Junior",
        salary=50000,
        department_id=department.id,
        user_id=other_user.id,
    )
    db_session.add_all([employee, other_employee])
    db_session.commit()

    form_data = {
        "document_name": "Employment contract",
        "document_type": "CONTRACT",
    }
    files = {"file": ("contract.pdf", b"test pdf content", "application/pdf")}
    headers = _authorization_header(employee_user)

    response = client.post(
        "/document/my/documents",
        data=form_data,
        files=files,
        headers=headers,
    )
    removed_upload_response = client.post(
        f"/document/employees/{other_employee.id}/documents",
        data=form_data,
        files=files,
        headers=headers,
    )

    assert response.status_code == 201, response.text
    assert response.json()["data"]["employee_id"] == employee.id
    assert removed_upload_response.status_code == 405
