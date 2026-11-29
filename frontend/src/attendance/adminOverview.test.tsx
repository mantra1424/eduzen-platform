import { screen, within } from '@testing-library/react'

import { setToken } from '../api/token'
import type { AttendanceOverview, AttendanceStats, User } from '../api/types'
import { admin, collegeOrg, companyOrg, emptyOverview, healthy } from '../test/fixtures'
import { mockApi, renderAt } from '../test/utils'

beforeEach(() => {
  localStorage.clear()
  setToken('valid.token')
})

function stats(present: number, absent: number, below: boolean): AttendanceStats {
  const counted = present + absent
  return {
    present,
    late: 0,
    absent,
    excused: 0,
    counted,
    percentage: Math.floor((present * 1000) / counted) / 10,
    below_threshold: below,
  }
}

const overview: AttendanceOverview = {
  threshold: 75,
  people: { admins: 1, instructors: 3, learners: 24, deactivated: 1 },
  group_count: 2,
  session_count: 36,
  sessions_last_30_days: 30,
  open_sessions: 2,
  overall: stats(400, 100, false), // 80.0%
  groups: [
    {
      group_id: 2,
      group_name: 'Operating Systems',
      learner_count: 16,
      session_count: 16,
      last_session_on: '2026-11-27',
      below_count: 3,
      ...stats(180, 76, false), // 70.3%
    },
    {
      group_id: 1,
      group_name: 'Database Systems',
      learner_count: 24,
      session_count: 20,
      last_session_on: '2026-11-27',
      below_count: 0,
      ...stats(220, 24, false),
    },
  ],
  at_risk_total: 12,
  at_risk: [
    {
      user_id: 5,
      name: 'Rohan Desai',
      email: 'rohan@svmit.edu',
      groups: [
        { group_id: 2, group_name: 'Operating Systems', ...stats(4, 8, true) }, // 33.3%
        { group_id: 1, group_name: 'Database Systems', ...stats(7, 3, true) }, // 70.0%
      ],
    },
  ],
  weekly: [
    { week_start: '2026-11-16', sessions: 0, percentage: null },
    { week_start: '2026-11-23', sessions: 10, percentage: 72.5 },
  ],
}

function showDashboard(user: User, data: AttendanceOverview, org = collegeOrg) {
  mockApi({
    'GET /auth/me': [200, user],
    'GET /organizations/me': [200, org],
    'GET /health': [200, healthy],
    'GET /attendance/overview': [200, data],
  })
  renderAt('/')
}

describe('admin dashboard', () => {
  it('shows the key numbers', async () => {
    showDashboard(admin, overview)

    const tiles = await screen.findByRole('list', { name: 'Key numbers' })
    expect(within(tiles).getByText('80.0%')).toBeInTheDocument()
    expect(within(tiles).getByText('12')).toBeInTheDocument() // below 75%
    expect(within(tiles).getByText('24')).toBeInTheDocument() // students
    expect(within(tiles).getByText(/3 teachers · 1 deactivated/)).toBeInTheDocument()
    expect(within(tiles).getByText(/in 2 classrooms · 2 still open/)).toBeInTheDocument()
  })

  it('lists each student once, with every class they are below in', async () => {
    showDashboard(admin, overview)

    const card = await screen.findByRole('region', { name: 'Below 75%' })
    expect(within(card).getAllByText('Rohan Desai')).toHaveLength(1)
    expect(within(card).getByText(/33\.3%/)).toHaveTextContent('33.3% (4 of 12)')
    expect(within(card).getByText(/70\.0%/)).toHaveTextContent('70.0% (7 of 10)')
    expect(within(card).getByRole('link', { name: 'Operating Systems' })).toHaveAttribute(
      'href',
      '/groups/2/attendance',
    )
    expect(within(card).getByRole('link', { name: 'Database Systems' })).toHaveAttribute(
      'href',
      '/groups/1/attendance',
    )
    // 12 below, 1 shown: says the list is cut short.
    expect(within(card).getByText(/Showing the lowest 1 of 12 students/)).toBeInTheDocument()
  })

  it('shows each classroom, lowest attendance first, with its below count', async () => {
    showDashboard(admin, overview)

    const table = await screen.findByRole('table')
    const rows = within(table).getAllByRole('row').slice(1)
    expect(rows.map((r) => within(r).getByRole('link').textContent)).toEqual([
      'Operating Systems',
      'Database Systems',
    ])
    expect(within(rows[0]).getByText('70.3%')).toBeInTheDocument()
    expect(within(rows[0]).getByText('3')).toHaveClass('badge', 'danger')
    expect(within(rows[0]).getByText('16 students · 16 sessions')).toBeInTheDocument()
  })

  it('describes every week of the chart for screen readers', async () => {
    showDashboard(admin, overview)

    await screen.findByRole('region', { name: 'Attendance by week' })
    // The date follows the browser's language: "16 Nov" or "Nov 16".
    expect(screen.getByLabelText(/^Week of (16 Nov|Nov 16): no sessions$/)).toBeInTheDocument()
    expect(
      screen.getByLabelText(/^Week of (23 Nov|Nov 23): 72\.5% attendance, 10 sessions$/),
    ).toBeInTheDocument()
  })

  it('handles an organisation with no attendance yet', async () => {
    showDashboard(admin, emptyOverview)

    expect(await screen.findByText(/No classrooms yet/)).toBeInTheDocument()
    expect(screen.getByText('Every student is at or above 75%.')).toBeInTheDocument()
    expect(screen.getByText('No attendance recorded in the last 2 weeks.')).toBeInTheDocument()
    expect(screen.getByText('No data yet')).toBeInTheDocument()
  })

  it('uses company wording', async () => {
    showDashboard(admin, overview, companyOrg)

    const tiles = await screen.findByRole('list', { name: 'Key numbers' })
    expect(within(tiles).getByText('Employees')).toBeInTheDocument()
    expect(within(tiles).getByText(/3 trainers/)).toBeInTheDocument()
    expect(screen.getByRole('heading', { name: 'Teams' })).toBeInTheDocument()
  })

  it('shows an error if the numbers cannot load', async () => {
    mockApi({
      'GET /auth/me': [200, admin],
      'GET /organizations/me': [200, collegeOrg],
      'GET /health': [200, healthy],
      'GET /attendance/overview': [500, { detail: 'Database unavailable' }],
    })
    renderAt('/')

    expect(await screen.findByRole('alert')).toHaveTextContent('Database unavailable')
  })
})
