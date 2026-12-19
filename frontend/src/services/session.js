import axios from 'axios'
import useAuthStore from '../store/authStore'

const auth = axios.create({ baseURL: '/api/auth', withCredentials: true })

let pending = null

/** True when the server answered that there is no valid session (not a network problem). */
export const isLoggedOutError = (error) => error.response?.status === 401

async function askForNewToken() {
  const { data } = await auth.post('/token/refresh/')
  return data.access
}

/**
 * Get a new access token from the cookie. Calls in this tab share one request, and tabs take
 * turns through a browser lock: when the cookie gets replaced, the next tab already sends the
 * new one instead of a used one.
 */
export function renewSession() {
  if (!pending) {
    const run = navigator.locks
      ? () => navigator.locks.request('agenda-session-renewal', askForNewToken)
      : askForNewToken
    pending = run()
      .then((access) => {
        useAuthStore.getState().setSession(access)
        return access
      })
      .catch((error) => {
        if (isLoggedOutError(error)) useAuthStore.getState().clearSession()
        throw error
      })
      .finally(() => {
        pending = null
      })
  }
  return pending
}

/** On page load: find out whether there is a session, without asking to log in again. */
export async function startSession() {
  useAuthStore.getState().setChecking()
  try {
    await renewSession()
  } catch (error) {
    if (!isLoggedOutError(error)) useAuthStore.getState().setOffline()
  }
}

export async function logIn(credentials) {
  const { data } = await auth.post('/token/', credentials)
  useAuthStore.getState().setSession(data.access)
}

export async function logOut() {
  try {
    await auth.post('/logout/')
  } finally {
    // Even without internet, this device forgets the session right away
    useAuthStore.getState().clearSession()
  }
}
