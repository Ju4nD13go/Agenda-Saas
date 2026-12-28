import { describe, expect, it, vi } from 'vitest'

import { queryClient } from '../lib/queryClient'
import useAuthStore from '../store/authStore'
import { logIn } from './session'

// The server says yes to the password
vi.mock('axios', () => ({
  default: { create: () => ({ post: vi.fn(async () => ({ data: { access: 'token-de-camila' } })) }) },
}))

describe('logIn', () => {
  it('forgets everything the previous account left on this device', async () => {
    queryClient.setQueryData(['me'], { email: 'juan@gmail.com' })
    queryClient.setQueryData(['business'], { name: 'Barbería La Esquina', slug: 'la-esquina' })

    await logIn({ email: 'camila@gmail.com', password: 'tijeras-y-peine' })

    // Camila must never see, share or print Juan's booking link
    expect(queryClient.getQueryData(['business'])).toBeUndefined()
    expect(queryClient.getQueryData(['me'])).toBeUndefined()
    expect(useAuthStore.getState().status).toBe('in')
  })
})
