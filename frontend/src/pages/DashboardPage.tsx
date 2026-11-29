import { useQuery } from '@tanstack/react-query'

import { api } from '../api/endpoints'
import { queryKeys } from '../api/queryKeys'
import { useAuth } from '../auth/AuthContext'
import { useOrganization } from '../auth/useOrganization'
import { AdminOverview } from '../attendance/AdminOverview'
import { MyAttendanceCard } from '../attendance/MyAttendanceCard'
import { roleLabel } from '../labels'

export function DashboardPage() {
  const { user } = useAuth()
  const organization = useOrganization()
  const isAdmin = user?.role === 'admin'
  // Only admins need to know whether the server is healthy.
  const health = useQuery({
    queryKey: queryKeys.health,
    queryFn: ({ signal }) => api.health(signal),
    enabled: isAdmin,
  })

  if (!user) return null // RequireAuth guarantees a user; this keeps TypeScript happy

  const org = organization.data
  return (
    <section>
      <h1>Welcome, {user.name}</h1>
      {org && (
        <p className="muted">
          {roleLabel(user.role, org.type)} at <strong>{org.name}</strong>
        </p>
      )}
      {organization.isError && <p className="error">{organization.error.message}</p>}

      {user.role === 'learner' && org && <MyAttendanceCard orgType={org.type} />}

      {isAdmin && org && <AdminOverview orgType={org.type} />}

      {isAdmin && (
        // A one-line status at the bottom: only interesting when something is wrong.
        <p className="system-status small" role="status" aria-live="polite">
          {health.isPending && <span className="muted">Checking the server…</span>}
          {health.isError && <span className="error">API unavailable: {health.error.message}</span>}
          {health.isSuccess && <span className="success">● API and database are running.</span>}
        </p>
      )}
    </section>
  )
}
