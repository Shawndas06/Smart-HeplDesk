export interface User {
  id: string
  username: string
  email: string
  full_name: string
  phone?: string
  role: UserRole
  department?: string
  telegram_chat_id?: string
  status: UserStatus
  notification_settings: NotificationSettings
  created_at: string
  updated_at: string
  last_login?: string
}

export interface NotificationSettings {
  telegram: boolean
  email: boolean
  working_hours: string
}

export type UserRole = 'employee' | 'dispatcher' | 'executor' | 'admin'
export type UserStatus = 'active' | 'inactive' | 'blocked'

export interface Task {
  id: string
  title: string
  description: string
  category: string
  location_id?: string
  priority: Priority
  status: Status
  created_by: string
  assigned_to?: string
  created_at: string
  updated_at: string
  due_date: string
  rating?: number
  rating_comment?: string
  attachments: string[]
  history: TaskEvent[]
}

export type Priority = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'
export type Status = 'OPEN' | 'IN_PROGRESS' | 'RESOLVED' | 'CLOSED' | 'REJECTED'

export interface TaskEvent {
  timestamp: string
  user_id: string
  action: string
  from_state?: string
  to_state?: string
  comment?: string
}

export interface Location {
  id: string
  name: string
  type: LocationType
  parent_id?: string
  full_path: string
  capacity?: number
  equipment: string[]
  description?: string
  is_active: boolean
  created_at: string
  updated_at: string
}

export type LocationType = 'campus' | 'building' | 'floor' | 'room' | 'area'

export interface TaskCreate {
  title: string
  description: string
  category: string
  location_id?: string
  priority: Priority
}

export interface TaskUpdate {
  title?: string
  description?: string
  category?: string
  location_id?: string
  priority?: Priority
}

export interface TaskAssign {
  assigned_to: string
}

export interface TaskRating {
  rating: number
  comment?: string
}

export interface DashboardStats {
  total_tasks: number
  open_tasks: number
  in_progress_tasks: number
  resolved_tasks: number
  closed_tasks: number
  avg_resolution_time: number
  tasks_by_priority: Record<Priority, number>
  tasks_by_category: Record<string, number>
}

