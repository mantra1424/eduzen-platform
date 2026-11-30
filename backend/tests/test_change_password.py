"""POST /auth/change-password: a logged-in person changes their own password."""

from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session

from app.auth.security import verify_password
from app.auth.throttle import MAX_FAILURES
from app.config import settings
from app.demo import COLLEGE_SLUG
from app.users.models import User
from tests.factories import DEFAULT_PASSWORD, auth_headers, make_org, make_user

NEW_PASSWORD = "a-brand-new-password"


@pytest.fixture
def user(session: Session) -> User:
    return make_user(session, make_org(session))


def change(client: TestClient, user: User, current: str = DEFAULT_PASSWORD, new=NEW_PASSWORD):
    return client.post(
        "/auth/change-password",
        json={"current_password": current, "new_password": new},
        headers=auth_headers(user),
    )


def login(client: TestClient, user: User, password: str):
    return client.post("/auth/login", json={"email": user.email, "password": password})


def test_new_password_works_and_old_one_does_not(client: TestClient, user: User):
    response = change(client, user)

    assert response.status_code == 200
    assert login(client, user, NEW_PASSWORD).status_code == 200
    assert login(client, user, DEFAULT_PASSWORD).status_code == 401


def test_new_password_is_stored_hashed(client: TestClient, session: Session, user: User):
    change(client, user)

    session.refresh(user)
    assert NEW_PASSWORD not in user.password_hash
    assert verify_password(NEW_PASSWORD, user.password_hash)


def test_must_be_logged_in(client: TestClient):
    response = client.post(
        "/auth/change-password",
        json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD},
    )
    assert response.status_code == 401


def test_wrong_current_password_changes_nothing(client: TestClient, user: User):
    response = change(client, user, current="not-my-password")

    # 400, not 401: the frontend logs people out when it sees a 401.
    assert response.status_code == 400
    assert response.json()["detail"] == "Your current password is wrong."
    assert login(client, user, DEFAULT_PASSWORD).status_code == 200


def test_new_password_must_be_different(client: TestClient, user: User):
    response = change(client, user, new=DEFAULT_PASSWORD)

    assert response.status_code == 400
    assert response.json()["detail"] == "Choose a password different from your current one."


@pytest.mark.parametrize("bad", ["short", "x" * 129])
def test_new_password_follows_the_password_rules(client: TestClient, user: User, bad: str):
    assert change(client, user, new=bad).status_code == 422


def test_guessing_the_current_password_is_limited(client: TestClient, user: User):
    """Otherwise a stolen login token could be used to guess the password without limit."""
    for _ in range(MAX_FAILURES):
        assert change(client, user, current="a-wrong-guess").status_code == 400

    locked = change(client, user)  # even the right password is refused now
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) > 0


def test_only_the_callers_password_changes(client: TestClient, session: Session, user: User):
    other = make_user(session, make_org(session, slug="acme"), email="ravi@acme.com")

    change(client, user)

    assert login(client, other, DEFAULT_PASSWORD).status_code == 200


def test_demo_passwords_cannot_be_changed(client: TestClient, session: Session):
    """A visitor could otherwise break the one-click demo logins until the nightly reset."""
    demo_user = make_user(session, make_org(session, slug=COLLEGE_SLUG), email="student@demo.com")

    response = change(client, demo_user)

    assert response.status_code == 403
    assert response.json()["detail"] == "Demo account passwords can't be changed."
    assert login(client, demo_user, DEFAULT_PASSWORD).status_code == 200


def test_a_correct_password_clears_earlier_wrong_guesses(client: TestClient, user: User):
    """The same rule as login: a few typos, then the right password, starts a fresh count."""
    for _ in range(MAX_FAILURES - 1):
        change(client, user, current="a-typo")
    assert change(client, user).status_code == 200

    assert change(client, user, current="a-typo").status_code == 400
    assert change(client, user, current=NEW_PASSWORD, new="another-new-one").status_code == 200


# --- old logins end ----------------------------------------------------------------


def me(client: TestClient, token: str):
    return client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})


def test_every_old_login_ends_and_this_one_carries_on(client: TestClient, user: User):
    laptop, phone = (login(client, user, DEFAULT_PASSWORD).json()["access_token"] for _ in range(2))
    response = client.post(
        "/auth/change-password",
        json={"current_password": DEFAULT_PASSWORD, "new_password": NEW_PASSWORD},
        headers={"Authorization": f"Bearer {laptop}"},
    )

    assert me(client, phone).status_code == 401
    assert me(client, laptop).status_code == 401
    assert me(client, response.json()["access_token"]).status_code == 200
    # Logging in afterwards works too.
    assert me(client, login(client, user, NEW_PASSWORD).json()["access_token"]).status_code == 200


def test_old_login_cannot_change_the_password_back(client: TestClient, user: User):
    old = auth_headers(user)
    change(client, user)

    response = client.post(
        "/auth/change-password",
        json={"current_password": NEW_PASSWORD, "new_password": DEFAULT_PASSWORD},
        headers=old,
    )
    assert response.status_code == 401


def test_a_second_change_ends_the_login_from_the_first(client: TestClient, user: User):
    first = change(client, user).json()["access_token"]
    second = change(client, user, current=NEW_PASSWORD, new="yet-another-one").json()

    assert me(client, first).status_code == 401
    assert me(client, second["access_token"]).status_code == 200


def test_failed_change_ends_no_logins(client: TestClient, user: User):
    token = login(client, user, DEFAULT_PASSWORD).json()["access_token"]
    change(client, user, current="not-my-password")
    change(client, user, new=DEFAULT_PASSWORD)
    assert me(client, token).status_code == 200


def test_other_peoples_logins_are_not_affected(client: TestClient, session: Session, user: User):
    other = make_user(session, make_org(session, slug="acme"), email="ravi@acme.com")
    token = login(client, other, DEFAULT_PASSWORD).json()["access_token"]
    change(client, user)
    assert me(client, token).status_code == 200


def _token_without_version(user: User, **extra) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "org_id": user.org_id,
        "role": user.role.value,
        "iat": now,
        "exp": now + timedelta(hours=1),
    }
    return jwt.encode(payload | extra, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def test_tokens_from_before_this_feature_work_until_the_password_changes(
    client: TestClient, user: User
):
    """Releasing this mustn't log everyone out."""
    token = _token_without_version(user)
    assert me(client, token).status_code == 200
    change(client, user)
    assert me(client, token).status_code == 401


@pytest.mark.parametrize("bad", [None, "x", [], {}])
def test_malformed_version_is_rejected(client: TestClient, user: User, bad):
    assert me(client, _token_without_version(user, ver=bad)).status_code == 401
