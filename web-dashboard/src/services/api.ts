import axios from 'axios'
import { Task, TaskCreate, TaskUpdate, TaskAssign, TaskRating, User, Location, DashboardStats } from '../types'

const API_BASE_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000'

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('access_token')
  const userId = localStorage.getItem('user_id')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  if (!config.headers.Authorization && (import.meta as any).env?.VITE_INTERNAL_TOKEN) {
    config.headers.Authorization = `Bearer ${(import.meta as any).env.VITE_INTERNAL_TOKEN}`
  }
  if (!config.headers['X-User-ID']) {
    config.headers['X-User-ID'] = userId || 'internal'
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      localStorage.removeItem('access_token')
      window.location.href = '/login'
    }
    return Promise.reject(error)
  }
)

export const tasksApi = {
  getTasks: (params?: {
    skip?: number
    limit?: number
    status?: string
    assigned_to?: string
    category?: string
    location_id?: string
  }) => api.get<Task[]>('/api/v1/tasks', { params }),
  
  getTask: (id: string) => api.get<Task>(`/api/v1/tasks/${id}`),
  
  createTask: (task: TaskCreate) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.post<Task>('/api/v1/tasks', task)
  },
  
  updateTask: (id: string, task: TaskUpdate) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.put<Task>(`/api/v1/tasks/${id}`, task)
  },
  
  assignTask: (id: string, assign: TaskAssign) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.post<Task>(`/api/v1/tasks/${id}/assign`, assign)
  },
  
  updateTaskStatus: (id: string, status: string, comment?: string) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    // Backend expects status/comment as query params
    return internalApi.patch<Task>(`/api/v1/tasks/${id}/status`, {}, { params: { status, comment } })
  },
  
  rateTask: (id: string, rating: TaskRating) => api.post<Task>(`/api/v1/tasks/${id}/rate`, rating),
  
  getTaskHistory: (id: string) => api.get(`/api/v1/tasks/${id}/history`),
  
  getUserTasks: (userId: string, status?: string) => 
    api.get<Task[]>(`/api/v1/tasks/user/${userId}`, { params: { status } }),
  
  deleteTask: (id: string) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.delete(`/api/v1/tasks/${id}`)
  },
}

export const usersApi = {
  getUsers: (params?: {
    skip?: number
    limit?: number
    role?: string
    status?: string
    department?: string
  }) => {
    // Use internal token for users list to satisfy gateway + user-service internal auth
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.get<User[]>('/api/v1/users', { params })
  },
  
  getUser: (id: string) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.get<User>(`/api/v1/users/${id}`)
  },
  
  createUser: (user: Partial<User>) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.post<User>('/api/v1/users', user)
  },
  
  updateUser: (id: string, user: Partial<User>) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.put<User>(`/api/v1/users/${id}`, user)
  },
  
  deleteUser: (id: string) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.delete(`/api/v1/users/${id}`)
  },
}

export const locationsApi = {
  getLocations: (params?: {
    skip?: number
    limit?: number
    location_type?: string
    parent_id?: string
    is_active?: boolean
  }) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.get<Location[]>('/api/v1/locations', { params })
  },
  
  getLocation: (id: string) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.get<Location>(`/api/v1/locations/${id}`)
  },
  
  createLocation: (location: Partial<Location>) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.post<Location>('/api/v1/locations', location)
  },
  
  updateLocation: (id: string, location: Partial<Location>) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.put<Location>(`/api/v1/locations/${id}`, location)
  },
  
  deleteLocation: (id: string) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.delete(`/api/v1/locations/${id}`)
  },
  
  searchLocations: (query: string, limit?: number) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.get<Location[]>(`/api/v1/locations/search/${query}`, { params: { limit } })
  },
  
  getLocationTree: (parentId?: string) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${((import.meta as any).env?.VITE_INTERNAL_TOKEN) || 'internal-secret-token'}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.get<Location[]>(`/api/v1/locations/tree`, { params: { parent_id: parentId } })
  },
}

export const filesApi = {
  getTaskFiles: (taskId: string) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${(import.meta as any).env?.VITE_INTERNAL_TOKEN || ''}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.get(`/api/v1/files/task/${taskId}`)
  },
  
  getDownloadUrl: (fileId: string) => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${(import.meta as any).env?.VITE_INTERNAL_TOKEN || ''}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.get(`/api/v1/files/${fileId}/url`)
  },
}

export const dashboardApi = {
  getStats: () => {
    const internalApi = axios.create({
      baseURL: API_BASE_URL,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${(import.meta as any).env?.VITE_INTERNAL_TOKEN || ''}`,
        'X-User-ID': localStorage.getItem('user_id') || 'internal',
      },
    })
    return internalApi.get<DashboardStats>('/api/v1/dashboard/stats')
  },
}

export default api
