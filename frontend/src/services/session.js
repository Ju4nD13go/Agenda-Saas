import axios from 'axios'
import useAuthStore from '../store/authStore'
import { queryClient } from '../lib/queryClient'

const auth = axios.create({ baseURL: '/api/auth', withCredentials: true })
const otherTabs = 'BroadcastChannel' in window ? new BroadcastChannel('agenda-session') : null

let pending = null
// Bumped when the session ends: a renewal that was already on its way must not bring it back
let generation = 0

/** True when the server answered that there is no valid session (not a network problem). */
export const isLoggedOutError = (error) => error.response?.status === 401

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms))

async function askForNewToken() {
  try {
    const { data } = await auth.post('/token/refresh/')
    return data.access
  } catch (error) {
    if (!isLoggedOutError(error)) throw error
    // Another tab may have just received a new cookie: ask once more before giving up
    await wait(500)
    const { data } = await auth.post('/token/refresh/')
    return data.access
  }
}

function endSession() {
  generation += 1
  useAuthStore.getState().clearSession()
  // The next person using this device must not see the previous one's data
  queryClient.clear()
}

otherTabs?.addEventListener('message', (event) => {
  if (event.data === 'logged-out') endSession()
})

/**
 * Get a new access token from the cookie. Calls in this tab share one request, and tabs take
 * turns through a browser lock, so the next tab already sends a freshly replaced cookie.
 */
export function renewSession() {
  if (!pending) {
    const started = generation
    const run = navigator.locks
      ? () => navigator.locks.request('agenda-session-renewal', askForNewToken)
      : askForNewToken
    pending = run()
      .then((access) => {
        if (started !== generation) throw new Error('The session ended while renewing')
        useAuthStore.getState().setSession(access)
        return access
      })
      .catch((error) => {
        if (isLoggedOutError(error)) endSession()
        throw error
      })
      .finally(() => {
        pending = null
      })
  }
  return pending
}

/** When a page needs it: find out whether there is a session, without asking to log in. */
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
  // Whoever used this device before must not leave their account details behind
  // (nor their business: its name and booking link)
  queryClient.clear()
  useAuthStore.getState().setSession(data.access)
}

/** A session that starts from a link (new password): the server already set the cookie. */
export function beginSession(access) {
  // Whoever used this device before must not leave their account details behind
  queryClient.clear()
  useAuthStore.getState().setSession(access)
  // Other tabs may show someone else's data; the cookie now belongs to this account
  otherTabs?.postMessage('logged-out')
}

/**
 * Ends the session on the server first. If that fails (no internet), the session stays as
 * it is and the error goes to the caller, so nobody believes they logged out when they didn't.
 */
export async function logOut() {
  await auth.post('/logout/')
  endSession()
  otherTabs?.postMessage('logged-out')
}
