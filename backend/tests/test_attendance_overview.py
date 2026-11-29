"""The admin dashboard's organisation-wide attendance numbers."""

from datetime import date, timedelta

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.attendance.models import AttendanceStatus
from app.attendance.summary import AT_RISK_LIMIT, WEEKS, org_overview
from app.clock import get_today
from app.main import app
from app.users.models import UserRole
from tests.factories import (
    add_to_group,
    auth_headers,
    make_attendance_session,
    make_group,
    make_org,
    make_user,
    mark,
)

P, A, L, E = (
    AttendanceStatus.present,
    AttendanceStatus.absent,
    AttendanceStatus.late,
    AttendanceStatus.excused,
)
TODAY = date(2026, 11, 25)  # a Wednesday
MONDAY = date(2026, 11, 23)


def setup_college(session: Session):
    """DBMS: Asha 2 of 4 counted (below), Ravi 5 of 5; OS: Asha 1 of 1, in a closed session."""
    org = make_org(session)
    admin = make_user(session, org, "admin@svmit.edu", UserRole.admin)
    teacher = make_user(session, org, "teacher@svmit.edu", UserRole.instructor)
    asha = make_user(session, org, "asha@svmit.edu")
    ravi = make_user(session, org, "ravi@svmit.edu")
    make_user(session, org, "left@svmit.edu", is_active=False)
    dbms = make_group(session, org, "DBMS")
    os_ = make_group(session, org, "OS")
    add_to_group(session, dbms, teacher, asha, ravi)
    add_to_group(session, os_, teacher, asha)

    for i, (asha_mark, ravi_mark) in enumerate([(P, P), (A, P), (L, L), (A, P), (E, P)]):
        lecture = make_attendance_session(session, dbms, teacher, held_on=TODAY - timedelta(i))
        mark(session, lecture, asha, asha_mark, marked_by=teacher)
        mark(session, lecture, ravi, ravi_mark, marked_by=teacher)
    lab = make_attendance_session(session, os_, teacher, held_on=TODAY - timedelta(days=40))
    mark(session, lab, asha, P, marked_by=teacher)
    lab.closed_at = lab.created_at
    session.add(lab)
    session.commit()
    return org, admin, teacher, asha, ravi, dbms, os_


def test_counts_people_groups_and_sessions(session: Session):
    org, *_ = setup_college(session)

    overview = org_overview(session, org.id, TODAY)

    assert overview.threshold == 75
    assert overview.people.model_dump() == {
        "admins": 1,
        "instructors": 1,
        "learners": 2,
        "deactivated": 1,
    }
    assert overview.group_count == 2
    assert overview.session_count == 6
    assert overview.sessions_last_30_days == 5  # the OS lab was 40 days ago
    assert overview.open_sessions == 5


def test_overall_and_per_group_attendance(session: Session):
    org, *_ = setup_college(session)

    overview = org_overview(session, org.id, TODAY)

    # DBMS: Asha 2 of 4 + Ravi 5 of 5 = 7 of 9 (excused left out). OS: 1 of 1. Total 8 of 10.
    assert overview.overall.counted == 10
    assert overview.overall.percentage == 80.0
    dbms, os_ = overview.groups  # lowest attendance first
    assert (dbms.group_name, dbms.percentage, dbms.below_count) == ("DBMS", 77.7, 1)
    assert (dbms.learner_count, dbms.session_count) == (2, 5)
    assert dbms.last_session_on == TODAY
    assert (os_.group_name, os_.percentage, os_.below_count) == ("OS", 100.0, 0)


def test_at_risk_lists_learners_below_the_threshold(session: Session):
    org, *_ = setup_college(session)

    overview = org_overview(session, org.id, TODAY)

    assert overview.at_risk_total == 1
    [asha] = overview.at_risk
    assert (asha.name, asha.email) == ("Asha", "asha@svmit.edu")
    [dbms] = asha.groups  # she's fine in OS, so only DBMS is listed
    assert (dbms.group_name, dbms.percentage, dbms.counted) == ("DBMS", 50.0, 4)


def test_a_learner_below_in_several_groups_is_counted_once(session: Session):
    org, _, teacher, asha, _, _, os_ = setup_college(session)
    for _ in range(3):
        lab = make_attendance_session(session, os_, teacher, held_on=TODAY)
        mark(session, lab, asha, A, marked_by=teacher)  # OS: 1 of 4 = 25%

    overview = org_overview(session, org.id, TODAY)

    assert overview.at_risk_total == 1
    [asha_row] = overview.at_risk
    assert [(g.group_name, g.percentage) for g in asha_row.groups] == [
        ("OS", 25.0),  # lowest first
        ("DBMS", 50.0),
    ]


def test_at_risk_skips_people_who_left_and_is_capped(session: Session):
    org, _, teacher, asha, _, dbms, _ = setup_college(session)
    # Asha is deactivated: she shouldn't be on the list any more.
    asha.is_active = False
    session.add(asha)
    # Many absent learners: the list is capped but the total is not.
    lecture = make_attendance_session(session, dbms, teacher, held_on=TODAY)
    for i in range(AT_RISK_LIMIT + 3):
        learner = make_user(session, org, f"l{i}@svmit.edu")
        add_to_group(session, dbms, learner)
        mark(session, lecture, learner, A, marked_by=teacher)

    overview = org_overview(session, org.id, TODAY)

    assert overview.at_risk_total == AT_RISK_LIMIT + 3
    assert len(overview.at_risk) == AT_RISK_LIMIT
    assert "asha@svmit.edu" not in {r.email for r in overview.at_risk}
    assert all(r.groups[0].percentage == 0.0 for r in overview.at_risk)


def test_weekly_trend_covers_the_last_weeks_oldest_first(session: Session):
    org, *_ = setup_college(session)

    weekly = org_overview(session, org.id, TODAY).weekly

    assert len(weekly) == WEEKS
    assert weekly[-1].week_start == MONDAY
    assert all(w.week_start.weekday() == 0 for w in weekly)
    # This week: Mon-Wed sessions (3). Asha P, A, L and Ravi P, P, L: 5 of 6.
    assert (weekly[-1].sessions, weekly[-1].percentage) == (3, 83.3)
    # Last week: Thu and Fri. Asha A, E and Ravi P, P: 2 of 3.
    assert (weekly[-2].sessions, weekly[-2].percentage) == (2, 66.6)
    assert weekly[0].sessions == 0 and weekly[0].percentage is None


def test_empty_organisation(session: Session):
    org = make_org(session)
    make_user(session, org, "admin@svmit.edu", UserRole.admin)

    overview = org_overview(session, org.id, TODAY)

    assert overview.group_count == overview.session_count == overview.at_risk_total == 0
    assert overview.overall.percentage is None
    assert overview.groups == [] and overview.at_risk == []


# --- through the API -------------------------------------------------------------


def test_only_admins_can_see_the_overview(client: TestClient, session: Session):
    _, admin, teacher, asha, *_ = setup_college(session)
    app.dependency_overrides[get_today] = lambda: TODAY

    assert client.get("/attendance/overview", headers=auth_headers(admin)).status_code == 200
    assert client.get("/attendance/overview", headers=auth_headers(teacher)).status_code == 403
    assert client.get("/attendance/overview", headers=auth_headers(asha)).status_code == 403
    assert client.get("/attendance/overview").status_code == 401


def test_overview_never_includes_another_organisation(client: TestClient, session: Session):
    setup_college(session)
    other = make_org(session, slug="acme")
    other_admin = make_user(session, other, "admin@acme.com", UserRole.admin)
    app.dependency_overrides[get_today] = lambda: TODAY

    body = client.get("/attendance/overview", headers=auth_headers(other_admin)).json()

    assert body["group_count"] == body["session_count"] == body["at_risk_total"] == 0
    assert body["people"] == {"admins": 1, "instructors": 0, "learners": 0, "deactivated": 0}
