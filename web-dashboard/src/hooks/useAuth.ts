import { useState, useEffect } from 'react'
import api from '../services/api'

interface User {
  id: string
  username: string
  email: string
  full_name?: string
  first_name?: string
  last_name?: string
  role: string
  department?: string
  status: string
}

export function useAuth() {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    const init = async () => {
      try {
        const token = localStorage.getItem('access_token')
        if (token) {
          const me = await api.get('/api/v1/auth/me')
          const u = me.data.user
          setUser({
            id: u.id || u.sub || localStorage.getItem('user_id') || '',
            username: u.preferred_username || u.username || '',
            email: u.email || '',
            full_name: u.full_name || `${u.given_name || ''} ${u.family_name || ''}`.trim(),
            role: u.role || 'employee',
            department: u.department || undefined,
            status: 'active',
          })
        }
      } catch (e) {
        // ignore
      } finally {
        setLoading(false)
      }
    }
    init()
  }, [])

  const login = async (username: string, password: string) => {
    try {
      const { data } = await api.post('/api/v1/auth/login', { username, password }, { withCredentials: true })
      localStorage.setItem('access_token', data.access_token)
      try {
        const me = await api.get('/api/v1/auth/me')
        const u = me.data.user
        const mapped = {
          id: u.id || u.sub || '',
          username: u.preferred_username || u.username || username,
          email: u.email || '',
          full_name: u.full_name || `${u.given_name || ''} ${u.family_name || ''}`.trim(),
          role: u.role || 'employee',
          department: u.department || undefined,
          status: 'active',
        }
        localStorage.setItem('user_id', mapped.id)
        setUser(mapped)
      } catch (e) {
        // fallback minimal user
        setUser({ id: '', username, email: '', role: 'employee', status: 'active' })
      }
      return true
    } catch (error) {
      console.error('Login error:', error)
      return false
    }
  }

  const loginWithPassword = async (username: string, password: string) => {
    return await login(username, password)
  }

  const register = async (
    username: string,
    password: string,
    email: string,
    full_name: string,
    extras?: { phone?: string; department?: string; telegram_chat_id?: string }
  ) => {
    try {
      const payload: any = { username, password, email, full_name, ...extras }
      const { data } = await api.post('/api/v1/auth/register', payload, { withCredentials: true })
      if (data?.access_token) {
        localStorage.setItem('access_token', data.access_token)
        const me = await api.get('/api/v1/auth/me')
        const u = me.data.user
        const mapped = {
          id: u.id || u.sub || '',
          username: u.preferred_username || u.username || username,
          email: u.email || email,
          full_name: u.full_name || full_name,
          role: u.role || 'employee',
          department: u.department || extras?.department,
          status: 'active',
        }
        localStorage.setItem('user_id', mapped.id)
        setUser(mapped)
      }
      return true
    } catch (e) {
      console.error('Register error:', e)
      return false
    }
  }

  const logout = async () => {
    try {
      await api.post('/api/v1/auth/logout', {}, { withCredentials: true })
    } catch (e) {
      // ignore
    }
    localStorage.removeItem('access_token')
    localStorage.removeItem('user_id')
    setUser(null)
  }

  const refresh = async () => {
    try {
      const { data } = await api.post('/api/v1/auth/refresh', {}, { withCredentials: true })
      if (data?.access_token) {
        localStorage.setItem('access_token', data.access_token)
        return true
      }
      return false
    } catch {
      return false
    }
  }

  return {
    user,
    loading,
    login,
    loginWithPassword,
    register,
    logout,
    refresh,
    isAuthenticated: !!user
  }
}
