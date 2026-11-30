import { screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'

import { getToken, setToken } from '../api/token'
import { collegeOrg, student } from '../test/fixtures'
import { mockApi, renderAt, sentBody } from '../test/utils'

beforeEach(() => {
  localStorage.clear()
  setToken('old.token')
})

const CHANGE = 'POST /auth/change-password'
const changed = { access_token: 'new.token', token_type: 'bearer', user: student }

function show(reply?: readonly [number, unknown]) {
  const api = mockApi({
    'GET /auth/me': [200, student],
    'GET /organizations/me': [200, collegeOrg],
    ...(reply && { [CHANGE]: reply }),
  })
  renderAt('/account/password')
  return api
}

async function fill(current: string, next: string, confirm = next) {
  const me = userEvent.setup()
  await me.type(await screen.findByLabelText('Current password'), current)
  await me.type(screen.getByLabelText('New password'), next)
  await me.type(screen.getByLabelText('New password again'), confirm)
  await me.click(screen.getByRole('button', { name: 'Change password' }))
}

function changeRequests(api: ReturnType<typeof mockApi>): number {
  return api.mock.calls.filter(([input]) => String(input).endsWith('/change-password')).length
}

describe('change password', () => {
  it('changes it, keeps you logged in with the new token and empties the form', async () => {
    const api = show([200, changed])
    await fill('old-password', 'new-password-1')

    expect(await screen.findByText('Your password has been changed.')).toBeInTheDocument()
    expect(sentBody(api, CHANGE)).toEqual({
      current_password: 'old-password',
      new_password: 'new-password-1',
    })
    expect(getToken()).toBe('new.token')
    expect(screen.getByLabelText('Current password')).toHaveValue('')
    expect(screen.getByLabelText('New password')).toHaveValue('')
    expect(screen.getByLabelText('New password again')).toHaveValue('')
  })

  it("sends nothing when the new passwords don't match", async () => {
    const api = show()
    await fill('old-password', 'new-password-1', 'new-password-2')

    expect(await screen.findByRole('alert')).toHaveTextContent("The new passwords don't match.")
    expect(changeRequests(api)).toBe(0)
  })

  it("shows the server's reason and stays logged in", async () => {
    show([400, { detail: 'Your current password is wrong.' }])
    await fill('a-typo', 'new-password-1')

    expect(await screen.findByRole('alert')).toHaveTextContent('Your current password is wrong.')
    expect(getToken()).toBe('old.token')
    expect(screen.queryByText('Your password has been changed.')).not.toBeInTheDocument()
  })

  it('explains that demo passwords are fixed', async () => {
    show([403, { detail: "Demo account passwords can't be changed." }])
    await fill('demo-pass', 'new-password-1')
    expect(await screen.findByRole('alert')).toHaveTextContent("Demo account passwords can't")
  })

  it('sends one request however often the button is clicked', async () => {
    const api = show()
    const reply = api.getMockImplementation()!
    let finish = () => {}
    api.mockImplementation((input, init) =>
      String(input).endsWith('/change-password')
        ? new Promise((resolve) => {
            finish = () =>
              resolve(
                new Response(JSON.stringify(changed), {
                  status: 200,
                  headers: { 'Content-Type': 'application/json' },
                }),
              )
          })
        : reply(input, init),
    )
    await fill('old-password', 'new-password-1')
    const button = await screen.findByRole('button', { name: 'Changing…' })
    expect(button).toBeDisabled()
    await userEvent.setup().dblClick(button)
    finish()

    await screen.findByText('Your password has been changed.')
    expect(changeRequests(api)).toBe(1)
  })

  it('is linked from the header', async () => {
    show()
    expect(await screen.findByRole('link', { name: 'Change password' })).toHaveAttribute(
      'href',
      '/account/password',
    )
  })

  it('needs a login', async () => {
    localStorage.clear()
    mockApi({})
    const { router } = renderAt('/account/password')
    await waitFor(() => expect(router.state.location.pathname).toBe('/login'))
  })
})
