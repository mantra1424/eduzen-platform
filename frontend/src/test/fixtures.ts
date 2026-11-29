import type { AttendanceOverview, Organization, SessionDetail, User } from '../api/types'

export const collegeOrg: Organization = {
  id: 1,
  name: 'SVMIT',
  slug: 'svmit',
  type: 'college',
  low_attendance_threshold: 75,
  created_at: '2026-10-25T10:00:00Z',
}

export const companyOrg: Organization = {
  ...collegeOrg,
  name: 'Acme',
  slug: 'acme',
  type: 'company',
}

export const teacher: User = {
  id: 7,
  org_id: 1,
  email: 'priya@svmit.edu',
  name: 'Priya Shah',
  role: 'instructor',
  is_active: true,
  created_at: '2026-10-25T10:00:00Z',
}

export const healthy = { status: 'ok', database: 'ok' }

export const admin: User = {
  ...teacher,
  id: 1,
  email: 'dean@svmit.edu',
  name: 'Dean Mehta',
  role: 'admin',
}

export const student: User = {
  ...teacher,
  id: 8,
  email: 'ravi@svmit.edu',
  name: 'Ravi Patel',
  role: 'learner',
}

export const formerStudent: User = {
  ...student,
  id: 9,
  email: 'old@svmit.edu',
  name: 'Old Student',
  is_active: false,
}

export const ceSem5 = {
  id: 5,
  name: 'CE Sem 5',
  created_at: '2026-10-25T10:00:00Z',
  member_count: 2,
}
export const itSem3 = {
  id: 6,
  name: 'IT Sem 3',
  created_at: '2026-10-25T10:00:00Z',
  member_count: 0,
}

export function sessionDetail(overrides: Partial<SessionDetail> = {}): SessionDetail {
  return {
    id: 12,
    group_id: 5,
    group_name: 'CE Sem 5',
    held_on: '2026-10-26',
    topic: 'Unit 3: Joins',
    created_at: '2026-10-26T04:00:00Z',
    closed_at: null,
    can_edit: true,
    can_close: false,
    can_reopen: false,
    can_delete: true,
    read_only_reason: null,
    roster: [
      {
        user_id: 11,
        name: 'Asha Rao',
        email: 'asha@svmit.edu',
        is_member: true,
        status: null,
        marked_at: null,
      },
      {
        user_id: 8,
        name: 'Ravi Patel',
        email: 'ravi@svmit.edu',
        is_member: true,
        status: null,
        marked_at: null,
      },
    ],
    ...overrides,
  }
}

const noStats = {
  present: 0,
  late: 0,
  absent: 0,
  excused: 0,
  counted: 0,
  percentage: null,
  below_threshold: false,
}

/** An organisation with no attendance at all: the admin dashboard's empty state. */
export const emptyOverview: AttendanceOverview = {
  threshold: 75,
  people: { admins: 1, instructors: 0, learners: 0, deactivated: 0 },
  group_count: 0,
  session_count: 0,
  sessions_last_30_days: 0,
  open_sessions: 0,
  overall: noStats,
  groups: [],
  at_risk_total: 0,
  at_risk: [],
  weekly: [
    { week_start: '2026-11-16', sessions: 0, percentage: null },
    { week_start: '2026-11-23', sessions: 0, percentage: null },
  ],
}
