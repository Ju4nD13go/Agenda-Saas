import type { AxiosAdapter, InternalAxiosRequestConfig } from 'axios'
import { beforeEach, describe, expect, it } from 'vitest'

import api from '../services/api'
import useAuthStore from '../store/authStore'
import { appointmentsPanelList } from './generated/appointments/appointments'
import { businessesMeServicesUpdate } from './generated/businesses/businesses'
import { invitationsRetrieve } from './generated/invitations/invitations'
import { usersMeRetrieve } from './generated/users/users'

let requests: InternalAxiosRequestConfig[] = []

beforeEach(() => {
  requests = []
  const adapter: AxiosAdapter = async (config) => {
    requests.push(config)
    return { data: { ok: true }, status: 200, statusText: '', headers: {}, config }
  }
  api.defaults.adapter = adapter
  useAuthStore.getState().setSession('token-1')
})

describe('the generated client goes through the app’s axios', () => {
  it('calls /api/… with the session, and gives back only the answer’s body', async () => {
    const me = await usersMeRetrieve()

    expect(requests[0].baseURL).toBe('/api')
    expect(requests[0].url).toBe('/users/me/')
    expect(requests[0].method).toBe('get')
    expect(requests[0].headers.Authorization).toBe('Bearer token-1')
    expect(me).toEqual({ ok: true })
  })

  it('sends filters as query parameters', async () => {
    await appointmentsPanelList({ date: '2026-12-28', status: 'confirmed' })

    expect(requests[0].url).toBe('/appointments/panel/')
    expect(requests[0].params).toEqual({ date: '2026-12-28', status: 'confirmed' })
  })

  it('sends the body of a change as JSON', async () => {
    await businessesMeServicesUpdate(7, { price: '25000' })

    expect(requests[0].url).toBe('/businesses/me/services/7/')
    expect(requests[0].method).toBe('put')
    expect(JSON.parse(requests[0].data)).toEqual({ price: '25000' })
  })
})

describe('the token never leaves /api', () => {
  it('extra options can’t change where the request goes', async () => {
    await usersMeRetrieve({
      baseURL: 'https://otro-sitio.com',
      url: '/robar',
      method: 'post',
      allowAbsoluteUrls: true,
      headers: { 'X-Extra': 'sí' },
    })

    expect(requests[0].baseURL).toBe('/api')
    expect(requests[0].url).toBe('/users/me/')
    expect(requests[0].method).toBe('get')
    expect(requests[0].allowAbsoluteUrls).toBe(false)
    expect(requests[0].headers['X-Extra']).toBe('sí')
  })

  it('a strange value in the address can’t reach another endpoint', async () => {
    await invitationsRetrieve('abc/../../users/me?x=1')

    expect(requests[0].url).toBe('/invitations/abc%2F..%2F..%2Fusers%2Fme%3Fx%3D1/')
  })

  it('a full address stays under /api', () => {
    expect(api.getUri({ url: 'https://otro-sitio.com/robar' })).toBe('/api/https://otro-sitio.com/robar')
  })
})
