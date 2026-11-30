"""Public signup is capped per rolling 24 hours, for everyone together."""

import threading
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func
from sqlmodel import Session, select

from app.config import settings
from app.db import engine
from app.demo import COLLEGE_SLUG
from app.errors import RateLimitError
from app.organizations.models import Organization, OrgType
from app.organizations.schemas import OrganizationSignup
from app.organizations.service import signup_organization
from app.users.models import User
from tests.factories import DEFAULT_PASSWORD, make_org, make_user

LIMIT = 3


@pytest.fixture(autouse=True)
def small_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "max_signups_per_day", LIMIT)


def payload(n: int) -> dict:
    return {
        "org_name": f"College {n}",
        "slug": f"limit-college-{n}",
        "type": "college",
        "admin_name": "Priya Shah",
        "admin_email": f"priya{n}@limit.example.com",
        "admin_password": "a-strong-password",
    }


def signup(client: TestClient, n: int):
    return client.post("/organizations", json=payload(n))


def age(session: Session, org: Organization, hours: float) -> None:
    org.created_at = datetime.now(UTC) - timedelta(hours=hours)
    session.add(org)
    session.commit()


def test_signups_stop_at_the_limit_and_create_nothing(client: TestClient, session: Session):
    assert [signup(client, n).status_code for n in range(LIMIT)] == [201] * LIMIT

    refused = signup(client, LIMIT)

    assert refused.status_code == 429
    assert "Too many new organisations" in refused.json()["detail"]
    assert 0 < int(refused.headers["Retry-After"]) <= 24 * 60 * 60
    assert session.exec(select(func.count()).select_from(Organization)).one() == LIMIT
    assert session.exec(select(func.count()).select_from(User)).one() == LIMIT


def test_faked_visitor_ip_does_not_help(client: TestClient):
    for n in range(LIMIT):
        signup(client, n)
    response = client.post(
        "/organizations", json=payload(9), headers={"X-Forwarded-For": "203.0.113.9"}
    )
    assert response.status_code == 429


def test_old_organisations_do_not_count(client: TestClient, session: Session):
    for n in range(LIMIT):
        age(session, make_org(session, slug=f"old-{n}"), hours=25)
    assert signup(client, 0).status_code == 201


def test_retry_after_is_when_the_oldest_signup_leaves_the_window(
    client: TestClient, session: Session
):
    for n, hours in enumerate((23, 2, 1)):
        age(session, make_org(session, slug=f"recent-{n}"), hours)
    wait = int(signup(client, 0).headers["Retry-After"])
    assert 3500 <= wait <= 3600  # the oldest is 23 hours old: one hour to go


def test_demo_organisations_do_not_use_up_signups(client: TestClient, session: Session):
    make_org(session, slug=COLLEGE_SLUG)
    assert [signup(client, n).status_code for n in range(LIMIT)] == [201] * LIMIT


def test_failed_signups_do_not_use_up_the_limit(client: TestClient):
    signup(client, 0)
    for _ in range(LIMIT + 2):
        assert signup(client, 0).status_code == 409  # already taken
    assert signup(client, 1).status_code == 201


def test_limit_does_not_block_logging_in(client: TestClient, session: Session):
    make_user(session, make_org(session))
    for n in range(LIMIT):
        signup(client, n)
    response = client.post(
        "/auth/login", json={"email": "asha@svmit.edu", "password": DEFAULT_PASSWORD}
    )
    assert response.status_code == 200


def test_zero_turns_signup_off(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "max_signups_per_day", 0)
    assert signup(client, 0).status_code == 429


def test_simultaneous_signups_cannot_pass_the_limit(migrated_database: None):
    """Real connections and commits, unlike the other tests, so it cleans up after itself."""
    start = threading.Barrier(8)
    results: list[str] = []

    def attempt(n: int) -> None:
        data = OrganizationSignup(**payload(n) | {"type": OrgType.college})
        with Session(engine) as own_session:
            start.wait()
            try:
                signup_organization(own_session, data)
                results.append("created")
            except RateLimitError:
                results.append("refused")

    try:
        threads = [threading.Thread(target=attempt, args=(n,)) for n in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        assert sorted(results) == ["created"] * LIMIT + ["refused"] * (8 - LIMIT)
    finally:
        with Session(engine) as cleanup:
            ids = select(Organization.id).where(Organization.slug.like("limit-college-%"))
            cleanup.exec(delete(User).where(User.org_id.in_(ids)))
            cleanup.exec(delete(Organization).where(Organization.slug.like("limit-college-%")))
            cleanup.commit()
