import axios from 'axios'
import useAuthStore from '../store/authStore'
import { renewSession } from './session'

const api = axios.create({
  baseURL: '/api',
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use((config) => {
  const token = useAuthStore.getState().accessToken
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config
    const hadSession = Boolean(original?.headers?.Authorization)
    if (error.response?.status === 401 && hadSession && !original._retry) {
      original._retry = true
      // The 15-minute token expired: get a new one quietly and repeat the request.
      // If the session really ended, renewSession marks it and the app shows the login.
      const access = await renewSession()
      original.headers.Authorization = `Bearer ${access}`
      return api(original)
    }
    return Promise.reject(error)
  }
)

export default api
