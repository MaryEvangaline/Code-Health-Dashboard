import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import api, { tokens } from './api'

const AuthContext = createContext(null)
export const useAuth = () => useContext(AuthContext)

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(!!tokens.access)

  useEffect(() => {
    if (!tokens.access) return
    api.get('/auth/me/').then((r) => setUser(r.data)).catch(() => tokens.clear()).finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    const h = () => setUser(null)
    window.addEventListener('auth-expired', h)
    return () => window.removeEventListener('auth-expired', h)
  }, [])

  const login = useCallback(async (username, password) => {
    const { data } = await api.post('/auth/login/', { username, password })
    tokens.set(data)
    setUser((await api.get('/auth/me/')).data)
  }, [])

  const register = useCallback(async (username, password) => {
    await api.post('/auth/register/', { username, password })
    await login(username, password)
  }, [login])

  const logout = useCallback(() => { tokens.clear(); setUser(null) }, [])

  return <AuthContext.Provider value={{ user, loading, login, register, logout }}>{children}</AuthContext.Provider>
}
