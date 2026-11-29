import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router'

import { api } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import type { AttendanceOverview, OrgType, WeekAttendance } from '../api/types'
import { formatCalendarDate, formatShortDate } from '../dates'
import { groupLabel, groupsLabel, roleLabel } from '../labels'
import { percentageText } from './stats'

/** The admin's dashboard: organisation-wide attendance at a glance. */
export function AdminOverview({ orgType }: { orgType: OrgType }) {
  const overview = useQuery({
    queryKey: queryKeys.attendanceOverview,
    queryFn: ({ signal }) => api.attendanceOverview(signal),
  })

  if (overview.isPending) return <p>Loading attendance…</p>
  if (overview.isError) {
    return (
      <p className="error" role="alert">
        {overview.error.message}
      </p>
    )
  }
  const data = overview.data
  return (
    <div className="admin-overview">
      <StatTiles data={data} orgType={orgType} />
      <WeeklyChart weeks={data.weekly} threshold={data.threshold} />
      <div className="overview-columns">
        <AtRiskCard data={data} orgType={orgType} />
        <GroupsCard data={data} orgType={orgType} />
      </div>
    </div>
  )
}

function StatTiles({ data, orgType }: { data: AttendanceOverview; orgType: OrgType }) {
  const learners = `${roleLabel('learner', orgType)}s`
  const instructors = `${roleLabel('instructor', orgType)}s`.toLowerCase()
  const overallBelow = data.overall.below_threshold
  return (
    <ul className="stat-tiles" aria-label="Key numbers">
      <li className="card stat">
        <span className="stat-label">Overall attendance</span>
        <span className={`stat-value${overallBelow ? ' danger-text' : ''}`}>
          {percentageText(data.overall.percentage)}
        </span>
        <span className="stat-note">Target {data.threshold}% · every mark so far</span>
      </li>
      <li className="card stat">
        <span className="stat-label">Below {data.threshold}%</span>
        <span className={`stat-value${data.at_risk_total > 0 ? ' danger-text' : ''}`}>
          {data.at_risk_total}
        </span>
        <span className="stat-note">
          {learners.toLowerCase()} across all {groupsLabel(orgType).toLowerCase()}
        </span>
      </li>
      <li className="card stat">
        <span className="stat-label">{learners}</span>
        <span className="stat-value">{data.people.learners}</span>
        <span className="stat-note">
          {data.people.instructors} {instructors}
          {data.people.deactivated > 0 && ` · ${data.people.deactivated} deactivated`}
        </span>
      </li>
      <li className="card stat">
        <span className="stat-label">Sessions, last 30 days</span>
        <span className="stat-value">{data.sessions_last_30_days}</span>
        <span className="stat-note">
          in {data.group_count} {groupsLabel(orgType).toLowerCase()} · {data.open_sessions} still
          open
        </span>
      </li>
    </ul>
  )
}

/** One bar per week. Bars start at 0%, so their heights compare honestly. */
function WeeklyChart({ weeks, threshold }: { weeks: WeekAttendance[]; threshold: number }) {
  const hasData = weeks.some((w) => w.percentage !== null)
  return (
    <section className="card" aria-labelledby="weekly-heading">
      <h2 id="weekly-heading">Attendance by week</h2>
      {!hasData ? (
        <p className="muted">No attendance recorded in the last {weeks.length} weeks.</p>
      ) : (
        <>
          <p className="muted small">
            Last {weeks.length} weeks across the whole organisation. The line is the {threshold}%
            target.
          </p>
          <div className="week-chart">
            {/* Covers just the plot area, so the line's height maps straight to the %. */}
            <div className="week-overlay" aria-hidden="true">
              <div className="week-threshold" style={{ bottom: `${threshold}%` }}>
                <span>{threshold}%</span>
              </div>
            </div>
            <ol className="week-bars">
              {weeks.map((week, i) => {
                const label =
                  week.percentage === null
                    ? `Week of ${formatShortDate(week.week_start)}: no sessions`
                    : `Week of ${formatShortDate(week.week_start)}: ${percentageText(week.percentage)} attendance, ${week.sessions} ${week.sessions === 1 ? 'session' : 'sessions'}`
                const isLatest = i === weeks.length - 1
                return (
                  // Focusable so keyboard users get the same tooltip as mouse users.
                  <li key={week.week_start} className="week" tabIndex={0} aria-label={label}>
                    <div className="week-plot">
                      {week.percentage !== null && (
                        <div
                          className="week-bar"
                          style={{ height: `${Math.min(week.percentage, 100)}%` }}
                        />
                      )}
                      <span className="week-tooltip" aria-hidden="true">
                        {label}
                      </span>
                    </div>
                    <span className="week-label" aria-hidden="true">
                      {formatShortDate(week.week_start)}
                    </span>
                    {/* Only the latest value is written out; the rest are in the tooltip. */}
                    {isLatest && week.percentage !== null && (
                      <span className="week-value" aria-hidden="true">
                        {percentageText(week.percentage)}
                      </span>
                    )}
                  </li>
                )
              })}
            </ol>
          </div>
        </>
      )}
    </section>
  )
}

function AtRiskCard({ data, orgType }: { data: AttendanceOverview; orgType: OrgType }) {
  const learners = `${roleLabel('learner', orgType)}s`.toLowerCase()
  return (
    <section className="card" aria-labelledby="at-risk-heading">
      <h2 id="at-risk-heading">Below {data.threshold}%</h2>
      {data.at_risk_total === 0 ? (
        <p className="muted">
          Every {roleLabel('learner', orgType).toLowerCase()} is at or above {data.threshold}%.
        </p>
      ) : (
        <>
          <ul className="at-risk-list">
            {data.at_risk.map((learner) => (
              <li key={learner.user_id}>
                <strong>{learner.name}</strong>
                {/* One line per class they're below in, lowest first. */}
                <ul className="at-risk-groups">
                  {learner.groups.map((g) => (
                    <li key={g.group_id}>
                      <Link to={`/groups/${g.group_id}/attendance`}>{g.group_name}</Link>
                      <span className="at-risk-pct">
                        {percentageText(g.percentage)}{' '}
                        <span className="muted">
                          ({g.present + g.late} of {g.counted})
                        </span>
                      </span>
                    </li>
                  ))}
                </ul>
              </li>
            ))}
          </ul>
          {data.at_risk_total > data.at_risk.length && (
            <p className="muted small">
              Showing the lowest {data.at_risk.length} of {data.at_risk_total} {learners}. Each{' '}
              {groupLabel(orgType).toLowerCase()}'s Summary tab lists everyone.
            </p>
          )}
        </>
      )}
    </section>
  )
}

function GroupsCard({ data, orgType }: { data: AttendanceOverview; orgType: OrgType }) {
  return (
    <section className="card" aria-labelledby="groups-overview-heading">
      <h2 id="groups-overview-heading">{groupsLabel(orgType)}</h2>
      {data.groups.length === 0 ? (
        <p className="muted">
          No {groupsLabel(orgType).toLowerCase()} yet. <Link to="/groups">Create one</Link>.
        </p>
      ) : (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th scope="col">{groupLabel(orgType)}</th>
                <th scope="col" className="num">
                  Attendance
                </th>
                <th scope="col" className="num">
                  Below {data.threshold}%
                </th>
                <th scope="col">Last session</th>
              </tr>
            </thead>
            <tbody>
              {data.groups.map((g) => (
                <tr key={g.group_id}>
                  <th scope="row">
                    <Link to={`/groups/${g.group_id}/attendance`}>{g.group_name}</Link>
                    <br />
                    <span className="muted small">
                      {g.learner_count} {roleLabel('learner', orgType).toLowerCase()}
                      {g.learner_count === 1 ? '' : 's'} · {g.session_count} sessions
                    </span>
                  </th>
                  <td className="num">{percentageText(g.percentage)}</td>
                  <td className="num">
                    {g.below_count > 0 ? (
                      <span className="badge danger">{g.below_count}</span>
                    ) : (
                      <span className="muted">0</span>
                    )}
                  </td>
                  <td>{g.last_session_on ? formatCalendarDate(g.last_session_on) : '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  )
}
