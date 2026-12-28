import { AxiosError, type AxiosAdapter, type InternalAxiosRequestConfig } from 'axios'
import { beforeEach, describe, expect, it, vi } from 'vitest'

import useAuthStore from '../store/authStore'
import api from './api'
import { renewSession } from './session'

vi.mock('./session', () => ({ renewSession: vi.fn() }))

type Answer = { status: number; data?: unknown }

/** A pretend server: answers in this order and keeps every request it got. */
function server(...answers: Answer[]) {
  const requests: InternalAxiosRequestConfig[] = []
  const adapter: AxiosAdapter = async (config) => {
    requests.push(config)
    const { status, data = {} } = answers.shift() ?? { status: 200 }
    const response = { data, status, statusText: '', headers: {}, config }
    if (status >= 400) throw new AxiosError('fail', String(status), config, null, response)
    return response
  }
  api.defaults.adapter = adapter
  return requests
}

const renew = vi.mocked(renewSession)

// Like the real one: the new token is saved, and the request reads it from there
const renewsTo = (token: string) =>
  renew.mockImplementation(async () => {
    useAuthStore.getState().setSession(token)
    return token
  })

describe('api: the session on every request', () => {
  beforeEach(() => {
    renew.mockReset()
    useAuthStore.getState().clearSession()
  })

  it('sends the session token', async () => {
    useAuthStore.getState().setSession('token-1')
    const requests = server({ status: 200 })

    await api.get('/users/me/')

    expect(requests[0].headers.Authorization).toBe('Bearer token-1')
  })

  it('when the 15-minute token expired, renews it once and repeats the request', async () => {
    useAuthStore.getState().setSession('old')
    renewsTo('new')
    const requests = server({ status: 401 }, { status: 200, data: { email: 'ana@gmail.com' } })

    const response = await api.get('/users/me/')

    expect(renew).toHaveBeenCalledTimes(1)
    expect(requests[1].headers.Authorization).toBe('Bearer new')
    expect(response.data).toEqual({ email: 'ana@gmail.com' })
  })

  it('does not loop: a second 401 reaches the screen', async () => {
    useAuthStore.getState().setSession('old')
    renewsTo('new')
    server({ status: 401 }, { status: 401 })

    await expect(api.get('/users/me/')).rejects.toMatchObject({ response: { status: 401 } })
    expect(renew).toHaveBeenCalledTimes(1)
  })

  it('when the session really ended, the error reaches the screen', async () => {
    useAuthStore.getState().setSession('old')
    renew.mockRejectedValue(new Error('session ended'))
    server({ status: 401 })

    await expect(api.get('/users/me/')).rejects.toThrow('session ended')
  })

  it('without a session, a 401 is not renewed (a wrong password, for example)', async () => {
    server({ status: 401 })

    await expect(api.post('/auth/token/', {})).rejects.toMatchObject({ response: { status: 401 } })
    expect(renew).not.toHaveBeenCalled()
  })

  it('"too many tries" (429) reaches the screen as it came, to say "wait a moment"', async () => {
    useAuthStore.getState().setSession('token-1')
    server({ status: 429, data: { detail: 'Espera un rato.' } })

    await expect(api.post('/users/me/email/', {})).rejects.toMatchObject({
      response: { status: 429, data: { detail: 'Espera un rato.' } },
    })
    expect(renew).not.toHaveBeenCalled()
  })
})
