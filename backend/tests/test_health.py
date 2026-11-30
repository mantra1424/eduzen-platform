from fastapi.testclient import TestClient

from app.db import get_session
from app.main import app


def test_health_reports_database_ok(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_ping_does_not_touch_the_database(client: TestClient):
    def no_database():
        raise AssertionError("/ping must not use the database")

    app.dependency_overrides[get_session] = no_database
    response = client.get("/ping")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
