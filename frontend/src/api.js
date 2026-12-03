import axios from 'axios'

const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000/api' })

export const tokens = {
  get access() { return localStorage.getItem('access') },
  get refresh() { return localStorage.getItem('refresh') },
  set({ access, refresh }) {
    if (access) localStorage.setItem('access', access)
    if (refresh) localStorage.setItem('refresh', refresh)
  },
  clear() { localStorage.removeItem('access'); localStorage.removeItem('refresh') },
}

api.interceptors.request.use((cfg) => {
  if (tokens.access) cfg.headers.Authorization = `Bearer ${tokens.access}`
  return cfg
})

let refreshing = null
api.interceptors.response.use(
  (r) => r,
  async (err) => {
    const orig = err.config
    const isAuthCall = orig?.url?.startsWith('/auth/')
    if (err.response?.status === 401 && !orig._retried && !isAuthCall && tokens.refresh) {
      orig._retried = true
      try {
        refreshing ||= axios.post(`${api.defaults.baseURL}/auth/refresh/`, { refresh: tokens.refresh })
          .finally(() => { refreshing = null })
        const { data } = await refreshing
        tokens.set(data)
        return api(orig)
      } catch {
        tokens.clear()
        window.dispatchEvent(new Event('auth-expired'))
      }
    }
    return Promise.reject(err)
  },
)

export function errorMessage(err) {
  const d = err.response?.data
  if (!d) return err.message || 'Request failed'
  if (typeof d === 'string') return 'Server error'
  if (d.detail) return d.detail
  return Object.entries(d).map(([k, v]) => `${k}: ${[].concat(v).join(' ')}`).join(' | ')
}

export default api
