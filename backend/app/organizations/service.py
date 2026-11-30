import math
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, text
from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.auth.security import hash_password
from app.config import settings
from app.demo import DEMO_SLUGS
from app.errors import ConflictError, RateLimitError
from app.organizations.models import Organization
from app.organizations.schemas import OrganizationSignup
from app.users.models import User, UserRole

SIGNUP_WINDOW = timedelta(days=1)
_SIGNUP_LOCK = 7_301_001  # any fixed number, used for nothing else


def _ensure_signups_allowed(session: Session) -> None:
    """
    Refuse signups once the daily limit is reached, counting everyone's together.

    Not per visitor: visitors' IPs can be faked by calling the API directly, and a whole
    college can share one. Counted in the database, so restarts don't reset it. The cost:
    someone could use up the day's signups. Existing organisations are never affected.
    """
    # One signup at a time until commit or rollback, so simultaneous signups
    # can't all count before any of them is saved.
    session.exec(text("SELECT pg_advisory_xact_lock(:key)").bindparams(key=_SIGNUP_LOCK))

    now = datetime.now(UTC)
    count, oldest = session.exec(
        select(func.count(), func.min(Organization.created_at)).where(
            Organization.created_at > now - SIGNUP_WINDOW,
            Organization.slug.not_in(DEMO_SLUGS),  # recreated nightly; not signups
        )
    ).one()
    if count >= settings.max_signups_per_day:
        # A place frees up when the oldest signup in the window turns a day old.
        wait = (oldest + SIGNUP_WINDOW - now) if oldest else SIGNUP_WINDOW
        raise RateLimitError(
            "Too many new organisations have been created in the last day. Please try again later.",
            retry_after=max(1, math.ceil(wait.total_seconds())),
        )


def signup_organization(session: Session, data: OrganizationSignup) -> tuple[Organization, User]:
    """Create an organisation and its first admin together: both are saved, or neither."""
    _ensure_signups_allowed(session)

    # Friendly checks first, so the error says which value is taken.
    if session.exec(select(Organization).where(Organization.slug == data.slug)).first():
        raise ConflictError("That organisation URL is already taken.")
    if session.exec(select(User).where(User.email == data.admin_email)).first():
        raise ConflictError("An account with that email already exists.")

    org = Organization(name=data.org_name, slug=data.slug, type=data.type)
    session.add(org)
    session.flush()  # sends the INSERT so org.id exists, but doesn't commit yet

    admin = User(
        org_id=org.id,
        email=data.admin_email,
        name=data.admin_name,
        password_hash=hash_password(data.admin_password),
        role=UserRole.admin,
    )
    session.add(admin)
    try:
        session.commit()  # one commit for both rows
    except IntegrityError:
        # Backstop for two signups racing with the same slug or email:
        # the unique constraints catch it, and rollback undoes both rows.
        session.rollback()
        raise ConflictError("That organisation URL or email is already taken.") from None

    session.refresh(org)
    session.refresh(admin)
    return org, admin
