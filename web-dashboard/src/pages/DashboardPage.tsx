import { useState, useEffect } from 'react'
import { Container, Card, Text, Group, Button, Badge, Stack, Title, Paper, SimpleGrid, Loader, Center, Alert, Modal, Select } from '@mantine/core'
import { useNavigate } from 'react-router-dom'
import { IconClipboardList, IconUsers, IconMapPin, IconTrendingUp, IconRefresh, IconDownload, IconEye, IconUser, IconCheck, IconClock, IconAlertCircle } from '@tabler/icons-react'
import { tasksApi, usersApi } from '../services/api'
import { dashboardApi } from '../services/api'

interface Task {
  id: string
  title: string
  description: string
  status: string
  priority: string
  category: string
  created_at: string
  assigned_to?: string
  location?: string
}

interface Stats {
  total_tasks: number
  open_tasks: number
  in_progress_tasks: number
  resolved_tasks: number
  total_users: number
  active_users: number
}

const API_BASE = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000'

export function DashboardPage() {
  const navigate = useNavigate()
  const [tasks, setTasks] = useState<Task[]>([])
  const [stats, setStats] = useState<Stats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedTask, setSelectedTask] = useState<Task | null>(null)
  const [showViewModal, setShowViewModal] = useState(false)
  const [showAssignModal, setShowAssignModal] = useState(false)
  const [assignUserId, setAssignUserId] = useState<string>('')
  const [users, setUsers] = useState<{ value: string, label: string }[]>([])

  const loadData = async () => {
    try {
      setLoading(true)
      setError(null)

      // Загружаем статистику
      try {
        const res = await dashboardApi.getStats()
        if (res.status === 200) {
          const data: any = res.data
          setStats({
            total_tasks: Number(data.total_tasks || 0),
            open_tasks: Number(data.open_tasks || 0),
            in_progress_tasks: Number(data.in_progress_tasks || 0),
            resolved_tasks: Number(data.resolved_tasks || 0),
            total_users: Number(data.total_users || 0),
            active_users: Number(data.active_users || 0),
          })
        } else {
          console.warn('Stats API error:', res.status, res.statusText)
          setStats({
            total_tasks: 0,
            open_tasks: 0,
            in_progress_tasks: 0,
            resolved_tasks: 0,
            total_users: 0,
            active_users: 0
          })
        }
      } catch (err) {
        console.warn('Stats API error:', err)
        setStats({
          total_tasks: 0,
          open_tasks: 0,
          in_progress_tasks: 0,
          resolved_tasks: 0,
          total_users: 0,
          active_users: 0
        })
      }

      // Загружаем последние заявки
      try {
        const tasksResponse = await fetch(`${API_BASE}/api/v1/tasks?limit=10`, {
          headers: {
            'Authorization': 'Bearer internal-secret-token',
            'X-User-ID': 'internal'
          }
        })
        
        if (tasksResponse.ok) {
          const tasksData = await tasksResponse.json()
          setTasks(Array.isArray(tasksData) ? tasksData : [])
        } else {
          console.warn('Tasks API error:', tasksResponse.status, tasksResponse.statusText)
          setTasks([])
        }
      } catch (err) {
        console.warn('Tasks API error:', err)
        setTasks([])
      }
    } catch (err) {
      setError('Ошибка загрузки данных')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadData()
  }, [])

  const openAssign = async (task: Task) => {
    setSelectedTask(task)
    setAssignUserId('')
    setShowAssignModal(true)
    try {
      const res = await usersApi.getUsers({ limit: 100 })
      const list = (res.data || []).map((u: any) => ({ value: u.id, label: u.full_name || u.username }))
      setUsers(list)
    } catch {}
  }

  const handleAssign = async () => {
    if (!selectedTask || !assignUserId) return
    try {
      await tasksApi.assignTask(selectedTask.id, { assigned_to: assignUserId })
      setShowAssignModal(false)
      await loadData()
    } catch {}
  }

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'open': return 'yellow'
      case 'in_progress': return 'blue'
      case 'resolved': return 'green'
      case 'closed': return 'gray'
      default: return 'gray'
    }
  }

  const getStatusText = (status: string) => {
    switch (status.toLowerCase()) {
      case 'open': return 'Открыта'
      case 'in_progress': return 'В работе'
      case 'resolved': return 'Решена'
      case 'closed': return 'Закрыта'
      default: return status
    }
  }

  const getPriorityColor = (priority: string) => {
    switch (priority.toLowerCase()) {
      case 'low': return 'green'
      case 'medium': return 'blue'
      case 'high': return 'orange'
      case 'critical': return 'red'
      default: return 'gray'
    }
  }

  const exportToCSV = () => {
    if (!tasks.length) return
    
    const csvData = [
      ['ID', 'Название', 'Статус', 'Приоритет', 'Категория', 'Назначено', 'Создано'],
      ...tasks.map((task: Task) => [
        task.id,
        task.title,
        getStatusText(task.status),
        task.priority,
        task.category,
        task.assigned_to || 'Не назначено',
        new Date(task.created_at).toLocaleString('ru-RU')
      ])
    ]
    
    const csvContent = csvData.map(row => row.join(',')).join('\n')
    const blob = new Blob([csvContent], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `smart-helpdesk-tasks-${new Date().toISOString().split('T')[0]}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (loading) {
    return (
      <Center h={400}>
        <Stack align="center" gap="md">
          <Loader size="lg" />
          <Text>Загрузка Dashboard...</Text>
        </Stack>
      </Center>
    )
  }

  return (
    <Container fluid>
      <Stack gap="md">
        {/* Заголовок */}
        <Group justify="space-between">
          <div>
            <Title order={1}>🏢 Smart Helpdesk</Title>
            <Text c="dimmed">Панель управления системой заявок</Text>
          </div>
          <Group>
            <Button variant="outline" leftSection={<IconDownload size={16} />} onClick={exportToCSV}>
              Экспорт CSV
            </Button>
            <Button leftSection={<IconRefresh size={16} />} onClick={loadData}>
              Обновить
            </Button>
          </Group>
        </Group>

        {error && (
          <Alert icon={<IconAlertCircle size={16} />} color="red">
            {error}
          </Alert>
        )}

        {/* Статистика */}
        {stats && (
          <SimpleGrid cols={{ base: 1, sm: 2, md: 4 }} spacing="md">
            <Card withBorder p="md" radius="md" style={{ background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)', color: 'white' }}>
              <Group justify="space-between">
                <div>
                  <Text size="sm" c="rgba(255,255,255,0.8)">Всего заявок</Text>
                  <Text fw={700} size="xl" c="white">{stats.total_tasks}</Text>
                </div>
                <IconClipboardList size={32} />
              </Group>
            </Card>
            
            <Card withBorder p="md" radius="md" style={{ background: 'linear-gradient(135deg, #f093fb 0%, #f5576c 100%)', color: 'white' }}>
              <Group justify="space-between">
                <div>
                  <Text size="sm" c="rgba(255,255,255,0.8)">Открытые</Text>
                  <Text fw={700} size="xl" c="white">{stats.open_tasks}</Text>
                </div>
                <IconClock size={32} />
              </Group>
            </Card>
            
            <Card withBorder p="md" radius="md" style={{ background: 'linear-gradient(135deg, #4facfe 0%, #00f2fe 100%)', color: 'white' }}>
              <Group justify="space-between">
                <div>
                  <Text size="sm" c="rgba(255,255,255,0.8)">В работе</Text>
                  <Text fw={700} size="xl" c="white">{stats.in_progress_tasks}</Text>
                </div>
                <IconTrendingUp size={32} />
              </Group>
            </Card>
            
            <Card withBorder p="md" radius="md" style={{ background: 'linear-gradient(135deg, #43e97b 0%, #38f9d7 100%)', color: 'white' }}>
              <Group justify="space-between">
                <div>
                  <Text size="sm" c="rgba(255,255,255,0.8)">Решенные</Text>
                  <Text fw={700} size="xl" c="white">{stats.resolved_tasks}</Text>
                </div>
                <IconCheck size={32} />
              </Group>
            </Card>
          </SimpleGrid>
        )}

        {/* Последние заявки */}
        <Paper withBorder p="md" radius="md">
          <Group justify="space-between" mb="md">
            <Title order={3}>📋 Последние заявки</Title>
            <Badge size="lg" variant="light">{tasks.length} заявок</Badge>
          </Group>

          {tasks.length > 0 ? (
            <Stack gap="sm">
              {tasks.map((task: Task) => (
                <Card key={task.id} withBorder p="sm" radius="md" style={{ 
                  borderLeft: `4px solid ${getStatusColor(task.status) === 'yellow' ? '#ffa500' : 
                    getStatusColor(task.status) === 'blue' ? '#1976d2' : 
                    getStatusColor(task.status) === 'green' ? '#4caf50' : '#9e9e9e'}`
                }}>
                  <Group justify="space-between">
                    <div style={{ flex: 1 }}>
                      <Text fw={500} lineClamp={1}>{task.title}</Text>
                      <Text size="sm" c="dimmed" lineClamp={1}>{task.description}</Text>
                      <Group gap="xs" mt="xs">
                        <Badge size="sm" color={getStatusColor(task.status)} variant="light">
                          {getStatusText(task.status)}
                        </Badge>
                        <Badge size="sm" variant="outline" color={getPriorityColor(task.priority)}>
                          {task.priority}
                        </Badge>
                        <Badge size="sm" variant="outline">Категория: {task.category}</Badge>
                        {task.assigned_to && (
                          <Badge size="sm" variant="outline" color="blue">
                            Назначено: {task.assigned_to}
                          </Badge>
                        )}
                      </Group>
                    </div>
                    <Group gap="xs">
                      <Button size="xs" variant="outline" leftSection={<IconEye size={12} />} onClick={() => { setSelectedTask(task); setShowViewModal(true) }}>
                        Просмотр
                      </Button>
                      {!task.assigned_to && (
                        <Button size="xs" color="blue" leftSection={<IconUser size={12}  />} onClick={() => openAssign(task)}>
                          Назначить
                        </Button>
                      )}
                      {task.assigned_to && task.status !== 'resolved' && task.status !== 'closed' && (
                        <Button size="xs" color="green" leftSection={<IconCheck size={12} />} onClick={async () => {
                          try {
                            await tasksApi.updateTaskStatus(task.id, 'resolved')
                            await loadData()
                          } catch {}
                        }}>
                          Закрыть заявку
                        </Button>
                      )}
                    </Group>
                  </Group>
                </Card>
              ))}
            </Stack>
          ) : (
            <Center p="xl">
              <Stack align="center" gap="sm">
                <IconClipboardList size={48} color="gray" />
                <Text c="dimmed">Заявки не найдены</Text>
                <Text size="sm" c="dimmed" ta="center">
                  Заявки создаются через Telegram бот или веб-интерфейс
                </Text>
              </Stack>
            </Center>
          )}
        </Paper>

        {/* Модальное окно просмотра заявки */}
        <Modal
          opened={showViewModal}
          onClose={() => setShowViewModal(false)}
          title="Детали заявки"
          size="lg"
        >
          {selectedTask && (
            <Stack gap="md">
              <Group justify="space-between">
                <Title order={3}>{selectedTask.title}</Title>
                <Badge color={getStatusColor(selectedTask.status)}>
                  {getStatusText(selectedTask.status)}
                </Badge>
              </Group>
              <Text>{selectedTask.description}</Text>
              <Group gap="xs">
                <Badge variant="outline">Категория: {selectedTask.category}</Badge>
                <Badge variant="outline" color={getPriorityColor(selectedTask.priority)}>
                  Приоритет: {selectedTask.priority}
                </Badge>
                {selectedTask.assigned_to && (
                  <Badge variant="outline" color="blue">
                    Назначено: {selectedTask.assigned_to}
                  </Badge>
                )}
              </Group>
              <Text size="sm" c="dimmed">
                Создано: {new Date(selectedTask.created_at).toLocaleString('ru-RU')}
              </Text>
              <Group justify="flex-end">
                <Button onClick={() => openAssign(selectedTask!)} leftSection={<IconUser size={14} />}>
                  {selectedTask.assigned_to ? 'Переназначить' : 'Назначить'}
                </Button>
              </Group>
            </Stack>
          )}
        </Modal>

        {/* Назначить исполнителя */}
        <Modal opened={showAssignModal} onClose={() => setShowAssignModal(false)} title="Назначить исполнителя">
          <Stack gap="md">
            <Select data={users} value={assignUserId} onChange={(v: string | null) => setAssignUserId(v || '')} placeholder="Выберите пользователя" />
            <Group justify="flex-end">
              <Button onClick={handleAssign} disabled={!assignUserId}>Назначить</Button>
            </Group>
          </Stack>
        </Modal>

        {/* Быстрые действия */}
        <Paper withBorder p="md" radius="md">
          <Title order={3} mb="md">⚡ Быстрые действия</Title>
          <Group>
            <Button leftSection={<IconClipboardList size={16} />} variant="outline" onClick={() => navigate('/tasks')}>
              Все заявки
            </Button>
            <Button leftSection={<IconUsers size={16} />} variant="outline" onClick={() => navigate('/users')}>
              Пользователи
            </Button>
            <Button leftSection={<IconMapPin size={16} />} variant="outline" onClick={() => navigate('/locations')}>
              Помещения
            </Button>
            <Button leftSection={<IconTrendingUp size={16} />} variant="outline" onClick={() => navigate('/reports')}>
              Отчеты
            </Button>
          </Group>
        </Paper>
      </Stack>
    </Container>
  )
}
