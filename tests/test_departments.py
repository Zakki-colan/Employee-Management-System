from app.models.department import Department


def test_get_departments(client):
    response = client.get("/departments")

    assert response.status_code == 200


def test_department_pagination_total_counts_all_departments(client, db_session):
    db_session.add_all(
        [
            Department(name="Engineering"),
            Department(name="Operations"),
            Department(name="Finance"),
        ]
    )
    db_session.commit()

    response = client.get("/departments", params={"page": 2, "page_size": 2})

    assert response.status_code == 200
    data = response.json()["data"]
    assert len(data["items"]) == 1
    assert data["total"] == 3
    assert data["total_pages"] == 2


def test_get_department_not_found(client):
    response = client.get("/departments/999")

    assert response.status_code == 404
