import { create } from 'zustand'

// Sessions used to live in localStorage, where any script on the page could read them.
// Remove what older versions left behind.
localStorage.removeItem('access_token')
localStorage.removeItem('refresh_token')

/**
 * The short-lived access token lives only in memory. The long-lived key is an httpOnly
 * cookie that page code can never read; services/session.js uses it to get new tokens.
 *
 * status: 'checking' while the app finds out whether a session exists,
 *         'in' with a session, 'out' without one,
 *         'offline' when the server could not be reached (not the same as logged out).
 */
const useAuthStore = create((set) => ({
  accessToken: null,
  status: 'checking',
  setSession: (accessToken) => set({ accessToken, status: 'in' }),
  clearSession: () => set({ accessToken: null, status: 'out' }),
  setOffline: () => set({ status: 'offline' }),
  setChecking: () => set({ status: 'checking' }),
}))

export default useAuthStore
