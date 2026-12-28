import type { AxiosRequestConfig } from 'axios'

import api from '../services/api'

/**
 * Every function in src/api/generated/ calls the server through here: the app's one axios
 * instance, with the same session, the same token renewal and the same errors
 * (error.response.status) the screens already handle.
 *
 * `options` can add headers or a signal to cancel, but never change where the request goes:
 * the token must only reach our own /api.
 */
export const http = <T>(config: AxiosRequestConfig, options?: AxiosRequestConfig): Promise<T> => {
  const extra: AxiosRequestConfig = { ...options }
  delete extra.url
  delete extra.baseURL
  delete extra.method
  delete extra.allowAbsoluteUrls
  return api.request<T>({ ...config, ...extra }).then(({ data }) => data)
}
