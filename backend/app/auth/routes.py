import math

from fastapi import APIRouter, HTTPException, status
from sqlmodel import select

from app.auth.dependencies import CurrentUser
from app.auth.schemas import ChangePasswordRequest, LoginRequest, TokenResponse
from app.auth.security import (
    create_access_token,
    hash_password,
    verify_dummy_password,
    verify_password,
)
from app.auth.throttle import login_throttle
from app.db import SessionDep
from app.demo import DEMO_SLUGS
from app.errors import BadRequestError, ForbiddenError, RateLimitError
from app.organizations.models import Organization
from app.users.models import User
from app.users.schemas import UserPublic

router = APIRouter(prefix="/auth", tags=["auth"])


def _token_response(user: User) -> TokenResponse:
    token = create_access_token(
        user_id=user.id,
        org_id=user.org_id,
        role=user.role,
        token_version=user.token_version,
    )
    return TokenResponse(access_token=token, user=UserPublic.model_validate(user))


@router.post("/login")
def login(credentials: LoginRequest, session: SessionDep) -> TokenResponse:
    # Checked before the password, so even the right password is refused while
    # locked; otherwise an attacker could keep guessing during the lock.
    wait = login_throttle.seconds_locked(credentials.email)
    if wait:
        minutes = math.ceil(wait / 60)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=(
                "Too many failed login attempts. "
                f"Try again in {minutes} minute{'s' if minutes != 1 else ''}."
            ),
            headers={"Retry-After": str(wait)},
        )

    user = session.exec(select(User).where(User.email == credentials.email)).first()

    if user is None:
        verify_dummy_password(credentials.password)  # same timing as a real check
        valid = False
    else:
        valid = verify_password(credentials.password, user.password_hash)

    # Same message whether the email is unknown, the password is wrong, or the
    # account is deactivated, so the response doesn't reveal which emails exist.
    if not valid or not user.is_active:
        login_throttle.record_failure(credentials.email)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password"
        )

    login_throttle.record_success(credentials.email)
    return _token_response(user)


@router.get("/me")
def me(user: CurrentUser) -> UserPublic:
    """Who am I? The frontend calls this on page load to check the saved token still works."""
    return UserPublic.model_validate(user)


@router.post("/change-password")
def change_password(
    data: ChangePasswordRequest, user: CurrentUser, session: SessionDep
) -> TokenResponse:
    """
    The caller changes their own password. Every login they had stops working, on every
    device; the new token returned here keeps this one logged in.
    """
    # Otherwise a visitor could break the one-click demo logins until the next reset.
    if session.get(Organization, user.org_id).slug in DEMO_SLUGS:
        raise ForbiddenError("Demo account passwords can't be changed.")

    # Shares the login lockout, so a stolen login token can't be used to guess the
    # password without limit. Checked first, so even the right one is refused while locked.
    wait = login_throttle.seconds_locked(user.email)
    if wait:
        raise RateLimitError("Too many wrong passwords. Try again later.", retry_after=wait)

    if not verify_password(data.current_password, user.password_hash):
        login_throttle.record_failure(user.email)
        # 400, not 401: they are logged in, and the frontend logs people out on a 401.
        raise BadRequestError("Your current password is wrong.")
    login_throttle.record_success(user.email)

    if data.new_password == data.current_password:
        raise BadRequestError("Choose a password different from your current one.")

    user.password_hash = hash_password(data.new_password)
    user.token_version += 1
    session.add(user)
    session.commit()
    session.refresh(user)
    return _token_response(user)
