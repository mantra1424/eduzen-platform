import { useMutation } from '@tanstack/react-query'
import { type FormEvent, useState } from 'react'

import { api } from '../api/endpoints'
import { setToken } from '../api/token'
import { useAuth } from '../auth/AuthContext'
import { useSlowNotice, WAKING_MESSAGE } from '../wake'

export function ChangePasswordPage() {
  const { user } = useAuth()
  const [current, setCurrent] = useState('')
  const [next, setNext] = useState('')
  const [confirm, setConfirm] = useState('')
  const [mismatch, setMismatch] = useState(false)

  // Not retried automatically: if the first attempt went through, a retry would
  // send the old password and wrongly say it's wrong.
  const change = useMutation({
    mutationFn: () => api.changePassword(current, next),
    onSuccess: (result) => {
      // Every older login has just stopped working, this one included: use the new one.
      setToken(result.access_token)
      setCurrent('')
      setNext('')
      setConfirm('')
    },
  })
  const slow = useSlowNotice(change.isPending)

  function handleSubmit(event: FormEvent) {
    event.preventDefault()
    if (change.isPending) return
    change.reset() // clear the last result's message
    const differs = next !== confirm
    setMismatch(differs)
    if (!differs) change.mutate()
  }

  const error = mismatch ? "The new passwords don't match." : change.error?.message

  return (
    <section className="auth-page">
      <h1>Change password</h1>
      <p className="muted">You'll be logged out on every other device.</p>

      <form className="form" onSubmit={handleSubmit}>
        {/* Tells password managers which account to update. */}
        <input
          type="text"
          name="username"
          autoComplete="username"
          value={user?.email ?? ''}
          readOnly
          hidden
        />

        <label>
          Current password
          <input
            type="password"
            name="current_password"
            autoComplete="current-password"
            required
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
          />
        </label>

        <div className="field">
          <label htmlFor="new_password">New password</label>
          <input
            id="new_password"
            type="password"
            name="new_password"
            autoComplete="new-password"
            required
            minLength={8}
            maxLength={128}
            aria-describedby="new-password-hint"
            value={next}
            onChange={(e) => setNext(e.target.value)}
          />
          <small id="new-password-hint" className="muted">
            At least 8 characters
          </small>
        </div>

        <label>
          New password again
          <input
            type="password"
            name="confirm_password"
            autoComplete="new-password"
            required
            value={confirm}
            onChange={(e) => setConfirm(e.target.value)}
          />
        </label>

        {slow && (
          <p className="notice" role="status">
            {WAKING_MESSAGE}
          </p>
        )}
        {error && (
          <p className="error" role="alert">
            {error}
          </p>
        )}
        {change.isSuccess && !mismatch && (
          <p className="success" role="status">
            Your password has been changed.
          </p>
        )}

        <button type="submit" disabled={change.isPending}>
          {change.isPending ? 'Changing…' : 'Change password'}
        </button>
      </form>
    </section>
  )
}
