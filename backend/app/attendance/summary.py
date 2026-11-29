"""Attendance percentages: per student in a group, and per group for one student.

Percentage = (present + late) / (present + late + absent). Excused and unmarked
don't count either way. Marks count as soon as they're saved, closed session or not.
"""

from datetime import date, timedelta

from sqlalchemy import func
from sqlmodel import Session, select

from app.attendance.models import AttendanceRecord, AttendanceSession, AttendanceStatus
from app.attendance.schemas import (
    AtRiskGroup,
    AtRiskLearner,
    AttendanceOverview,
    AttendanceStats,
    GroupAttendanceSummary,
    GroupOverview,
    MyAttendance,
    MyGroupAttendance,
    PeopleCounts,
    StudentAttendance,
    WeekAttendance,
)
from app.groups.models import Group, GroupMember
from app.organizations.models import Organization
from app.users.models import User, UserRole


def compute_stats(present: int, late: int, absent: int, excused: int, threshold: int) -> dict:
    """The numbers for one person. Shared by both endpoints so they always agree."""
    attended = present + late
    counted = attended + absent
    if counted == 0:
        percentage, below = None, False  # no data yet: no warning either
    else:
        # Rounded *down* to 1 decimal using whole numbers, so the shown figure never
        # overstates attendance: 2999/4000 = 74.975% shows as 74.9, not 75.0.
        percentage = (attended * 1000 // counted) / 10
        # Exact integer comparison, independent of how the number is displayed.
        below = attended * 100 < threshold * counted
    return AttendanceStats(
        present=present,
        late=late,
        absent=absent,
        excused=excused,
        counted=counted,
        percentage=percentage,
        below_threshold=below,
    ).model_dump()


def _status_counts():
    """count(...) FILTER (WHERE status = ...) for each status, in a fixed order."""
    return [
        func.count().filter(AttendanceRecord.status == status)
        for status in (
            AttendanceStatus.present,
            AttendanceStatus.late,
            AttendanceStatus.absent,
            AttendanceStatus.excused,
        )
    ]


def _threshold(session: Session, org_id: int) -> int:
    return session.get(Organization, org_id).low_attendance_threshold


def group_summary(session: Session, group: Group) -> GroupAttendanceSummary:
    threshold = _threshold(session, group.org_id)

    # Query 1: every marked person's counts in this group's sessions.
    counts = {
        user_id: (present, late, absent, excused)
        for user_id, present, late, absent, excused in session.exec(
            select(AttendanceRecord.user_id, *_status_counts())
            .join(AttendanceSession, AttendanceSession.id == AttendanceRecord.session_id)
            .where(AttendanceSession.group_id == group.id)
            .group_by(AttendanceRecord.user_id)
        ).all()
    }

    # Query 2: who to list: current learner members, plus anyone with marks here.
    member_ids = set(
        session.exec(
            select(GroupMember.user_id)
            .join(User, User.id == GroupMember.user_id)
            .where(GroupMember.group_id == group.id, User.role == UserRole.learner)
        ).all()
    )
    people = session.exec(
        select(User).where(User.id.in_(member_ids | counts.keys())).order_by(User.name, User.id)
    ).all()

    session_count = session.exec(
        select(func.count())
        .select_from(AttendanceSession)
        .where(AttendanceSession.group_id == group.id)
    ).one()

    return GroupAttendanceSummary(
        group_id=group.id,
        group_name=group.name,
        threshold=threshold,
        session_count=session_count,
        students=[
            StudentAttendance(
                user_id=person.id,
                name=person.name,
                email=person.email,
                is_member=person.id in member_ids,
                **compute_stats(*counts.get(person.id, (0, 0, 0, 0)), threshold),
            )
            for person in people
        ],
    )


def my_attendance(session: Session, user: User) -> MyAttendance:
    threshold = _threshold(session, user.org_id)

    # Query 1: my counts per group.
    counts = {
        group_id: (present, late, absent, excused)
        for group_id, present, late, absent, excused in session.exec(
            select(AttendanceSession.group_id, *_status_counts())
            .join(AttendanceSession, AttendanceSession.id == AttendanceRecord.session_id)
            .where(AttendanceRecord.user_id == user.id)
            .group_by(AttendanceSession.group_id)
        ).all()
    }

    # Query 2: groups to show: ones I'm in, plus ones I have marks in.
    my_group_ids = set(
        session.exec(select(GroupMember.group_id).where(GroupMember.user_id == user.id)).all()
    )
    groups = session.exec(
        select(Group)
        .where(Group.id.in_(my_group_ids | counts.keys()), Group.org_id == user.org_id)
        .order_by(Group.name)
    ).all()

    return MyAttendance(
        threshold=threshold,
        groups=[
            MyGroupAttendance(
                group_id=group.id,
                group_name=group.name,
                **compute_stats(*counts.get(group.id, (0, 0, 0, 0)), threshold),
            )
            for group in groups
        ],
    )


# --- admin dashboard --------------------------------------------------------------

AT_RISK_LIMIT = 10
WEEKS = 8


def org_overview(session: Session, org_id: int, today: date) -> AttendanceOverview:
    """Everything the admin dashboard shows, for one organisation, in a handful of queries."""
    threshold = _threshold(session, org_id)
    zero = (0, 0, 0, 0)

    # People by role (active only), plus everyone deactivated.
    people = {"admin": 0, "instructor": 0, "learner": 0}
    deactivated = 0
    for role, is_active, n in session.exec(
        select(User.role, User.is_active, func.count())
        .where(User.org_id == org_id)
        .group_by(User.role, User.is_active)
    ).all():
        if is_active:
            people[role.value] += n
        else:
            deactivated += n

    groups = session.exec(select(Group).where(Group.org_id == org_id).order_by(Group.name)).all()

    # Current, active learner members of each group.
    members: dict[int, set[int]] = {g.id: set() for g in groups}
    for group_id, user_id in session.exec(
        select(GroupMember.group_id, GroupMember.user_id)
        .join(User, User.id == GroupMember.user_id)
        .where(User.org_id == org_id, User.role == UserRole.learner, User.is_active)
    ).all():
        members[group_id].add(user_id)

    # Sessions per group: how many, the latest date, how many still open.
    session_stats = {
        group_id: (count, last, still_open)
        for group_id, count, last, still_open in session.exec(
            select(
                AttendanceSession.group_id,
                func.count(),
                func.max(AttendanceSession.held_on),
                func.count().filter(AttendanceSession.closed_at.is_(None)),
            )
            .where(AttendanceSession.org_id == org_id)
            .group_by(AttendanceSession.group_id)
        ).all()
    }
    sessions_last_30_days = session.exec(
        select(func.count())
        .select_from(AttendanceSession)
        .where(
            AttendanceSession.org_id == org_id,
            AttendanceSession.held_on > today - timedelta(days=30),
        )
    ).one()

    # Each person's counts in each group: the basis for group totals and the at-risk list.
    per_person = {
        (user_id, group_id): (present, late, absent, excused)
        for user_id, group_id, present, late, absent, excused in session.exec(
            select(AttendanceRecord.user_id, AttendanceSession.group_id, *_status_counts())
            .join(AttendanceSession, AttendanceSession.id == AttendanceRecord.session_id)
            .where(AttendanceSession.org_id == org_id)
            .group_by(AttendanceRecord.user_id, AttendanceSession.group_id)
        ).all()
    }
    names = {
        user_id: (name, email)
        for user_id, name, email in session.exec(
            select(User.id, User.name, User.email).where(
                User.id.in_({u for ids in members.values() for u in ids})
            )
        ).all()
    }

    overall = [0, 0, 0, 0]
    group_rows: list[GroupOverview] = []
    below_in: dict[int, list[AtRiskGroup]] = {}  # learner -> groups they're below in
    for group in groups:
        totals = [0, 0, 0, 0]
        for (_, group_id), counts in per_person.items():
            if group_id == group.id:
                totals = [a + b for a, b in zip(totals, counts, strict=True)]
        overall = [a + b for a, b in zip(overall, totals, strict=True)]

        below = 0
        for user_id in members[group.id]:
            stats = compute_stats(*per_person.get((user_id, group.id), zero), threshold)
            if stats["below_threshold"]:
                below += 1
                below_in.setdefault(user_id, []).append(
                    AtRiskGroup(group_id=group.id, group_name=group.name, **stats)
                )

        count, last, _ = session_stats.get(group.id, (0, None, 0))
        group_rows.append(
            GroupOverview(
                group_id=group.id,
                group_name=group.name,
                learner_count=len(members[group.id]),
                session_count=count,
                last_session_on=last,
                below_count=below,
                **compute_stats(*totals, threshold),
            )
        )

    # Lowest attendance first; groups with no data yet go last.
    group_rows.sort(key=lambda g: (g.percentage is None, g.percentage or 0, g.group_name))
    at_risk = []
    for user_id, below_groups in below_in.items():
        below_groups.sort(key=lambda g: (g.percentage or 0, g.group_name))
        name, email = names[user_id]
        at_risk.append(AtRiskLearner(user_id=user_id, name=name, email=email, groups=below_groups))
    # Whoever has the single lowest percentage comes first.
    at_risk.sort(key=lambda r: (r.groups[0].percentage or 0, r.name))

    return AttendanceOverview(
        threshold=threshold,
        people=PeopleCounts(
            admins=people["admin"],
            instructors=people["instructor"],
            learners=people["learner"],
            deactivated=deactivated,
        ),
        group_count=len(groups),
        session_count=sum(c for c, _, _ in session_stats.values()),
        sessions_last_30_days=sessions_last_30_days,
        open_sessions=sum(o for _, _, o in session_stats.values()),
        overall=AttendanceStats(**compute_stats(*overall, threshold)),
        groups=group_rows,
        at_risk_total=len(at_risk),
        at_risk=at_risk[:AT_RISK_LIMIT],
        weekly=_weekly(session, org_id, today, threshold),
    )


def _weekly(session: Session, org_id: int, today: date, threshold: int) -> list[WeekAttendance]:
    """Attendance per week (Monday to Sunday) for the last WEEKS weeks, oldest first."""
    this_monday = today - timedelta(days=today.weekday())
    first_monday = this_monday - timedelta(weeks=WEEKS - 1)
    weeks = {first_monday + timedelta(weeks=i): [0, 0, 0, 0, 0] for i in range(WEEKS)}

    # Counts per session in the window; bucketed into weeks below.
    for held_on, present, late, absent, excused in session.exec(
        select(AttendanceSession.held_on, *_status_counts())
        .join(AttendanceRecord, AttendanceRecord.session_id == AttendanceSession.id, isouter=True)
        .where(
            AttendanceSession.org_id == org_id,
            AttendanceSession.held_on >= first_monday,
            AttendanceSession.held_on <= today,
        )
        .group_by(AttendanceSession.id, AttendanceSession.held_on)
    ).all():
        week = weeks[held_on - timedelta(days=held_on.weekday())]
        week[0] += 1
        for i, n in enumerate((present, late, absent, excused), start=1):
            week[i] += n

    return [
        WeekAttendance(
            week_start=monday,
            sessions=n_sessions,
            percentage=compute_stats(*counts, threshold)["percentage"],
        )
        for monday, (n_sessions, *counts) in weeks.items()
    ]
