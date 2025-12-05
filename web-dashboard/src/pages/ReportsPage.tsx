import { useState, useEffect } from 'react'
import { Paper, Title, Text, Stack, Group, Button, Select, Grid, Card, Loader, Center, Alert } from '@mantine/core'
import { IconDownload, IconRefresh, IconChartBar, IconTrendingUp, IconClipboardList, IconCalendar } from '@tabler/icons-react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LineChart, Line, PieChart, Pie, Cell } from 'recharts'

interface DashboardStats {
  total_tasks: number
  open_tasks: number
  in_progress_tasks: number
  resolved_tasks: number
  closed_tasks?: number
  total_users: number
  active_users: number
  tasks_by_status: Array<{ status: string; count: number }>
  tasks_by_priority: Array<{ priority: string; count: number }>
  tasks_by_category: Array<{ category: string; count: number }>
  tasks_timeline: Array<{ date: string; count: number }>
}

const API_BASE = (import.meta as any).env?.VITE_API_URL || window.location.origin.replace(':3000', ':8000')

const COLORS = ['#0088FE', '#00C49F', '#FFBB28', '#FF8042', '#8884D8']

export function ReportsPage() {
  const [stats, setStats] = useState<DashboardStats | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  // дата-диапазон пока не используется; можно добавить позже при появлении API
  const [reportType, setReportType] = useState<string>('overview')

  const loadStats = async () => {
    try {
      setLoading(true)
      setError(null)
      
      const response = await fetch(`${API_BASE}/api/v1/dashboard/stats`, {
        headers: {
          'Authorization': 'Bearer internal-secret-token',
          'X-User-ID': 'internal'
        }
      })
      
      if (response.ok) {
        const data = await response.json()
        // Преобразуем возможные словари в массивы для графиков
        const dictToArray = (obj: any, keyName: string) => {
          if (!obj || typeof obj !== 'object') return []
          return Object.keys(obj).map((k) => ({ [keyName]: k, count: Number(obj[k] || 0) }))
        }
        const tasksByPriorityArr = Array.isArray(data.tasks_by_priority)
          ? data.tasks_by_priority
          : dictToArray(data.tasks_by_priority, 'priority')
        const tasksByCategoryArr = Array.isArray(data.tasks_by_category)
          ? data.tasks_by_category
          : dictToArray(data.tasks_by_category, 'category')
        // Если tasks_by_status не передан массивом — собираем из суммарных полей
        const tasksByStatusArr = Array.isArray(data.tasks_by_status) ? data.tasks_by_status : [
          { status: 'open', count: Number((data.open_tasks ?? 0)) },
          { status: 'in_progress', count: Number((data.in_progress_tasks ?? 0)) },
          { status: 'resolved', count: Number((data.resolved_tasks ?? 0)) },
          { status: 'closed', count: Number((data.closed_tasks ?? 0)) },
        ]
        // Нормализация структуры ответа, чтобы графики не падали при отсутствующих полях
        const normalized: DashboardStats = {
          total_tasks: Number(data.total_tasks || 0),
          open_tasks: Number(data.open_tasks || 0),
          in_progress_tasks: Number(data.in_progress_tasks || 0),
          resolved_tasks: Number(data.resolved_tasks || 0),
          closed_tasks: Number(data.closed_tasks || 0),
          total_users: Number(data.total_users || 0),
          active_users: Number(data.active_users || 0),
          tasks_by_status: tasksByStatusArr,
          tasks_by_priority: tasksByPriorityArr,
          tasks_by_category: tasksByCategoryArr,
          tasks_timeline: Array.isArray(data.tasks_timeline) ? data.tasks_timeline : [],
        }
        setStats(normalized)
      } else {
        setError('Ошибка загрузки статистики')
      }
    } catch (err) {
      setError('Ошибка подключения к серверу')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadStats()
  }, [])

  const exportToCSV = () => {
    if (!stats) return
    
    const csvData = [
      ['Показатель', 'Значение'],
      ['Всего заявок', stats.total_tasks],
      ['Открытые заявки', stats.open_tasks],
      ['В работе', stats.in_progress_tasks],
      ['Решенные', stats.resolved_tasks],
      ['Всего пользователей', stats.total_users],
      ['Активные пользователи', stats.active_users]
    ]
    
    const csvContent = csvData.map(row => row.join(',')).join('\n')
    const blob = new Blob([csvContent], { type: 'text/csv' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `smart-helpdesk-report-${new Date().toISOString().split('T')[0]}.csv`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (loading) {
    return (
      <Center h={400}>
        <Stack align="center" gap="md">
          <Loader size="lg" />
          <Text>Загрузка отчетов...</Text>
        </Stack>
      </Center>
    )
  }

  if (error) {
    return (
      <Alert icon={<IconChartBar size={16} />} color="red">
        {error}
      </Alert>
    )
  }

  return (
    <Stack gap="md">
      <Group justify="space-between">
        <Title order={2}>Отчеты и аналитика</Title>
        <Group>
          <Select
            placeholder="Тип отчета"
            data={[
              { value: 'overview', label: 'Обзор' },
              { value: 'tasks', label: 'По заявкам' },
              { value: 'users', label: 'По пользователям' },
              { value: 'performance', label: 'Производительность' }
            ]}
            value={reportType}
            onChange={(value) => setReportType(value || 'overview')}
          />
          <Button leftSection={<IconDownload size={16} />} onClick={exportToCSV}>
            Экспорт CSV
          </Button>
          <Button variant="outline" leftSection={<IconRefresh size={16} />} onClick={loadStats}>
            Обновить
          </Button>
        </Group>
      </Group>

      {stats && (
        <>
          {/* Основные показатели */}
          <Grid>
            <Grid.Col span={{ base: 12, sm: 6, md: 3 }}>
              <Card withBorder p="md" radius="md">
                <Group justify="space-between">
                  <div>
                    <Text c="dimmed" size="sm" fw={500}>Всего заявок</Text>
                    <Text fw={700} size="xl">{stats.total_tasks}</Text>
                  </div>
                  <IconClipboardList size={24} color="blue" />
                </Group>
              </Card>
            </Grid.Col>
            
            <Grid.Col span={{ base: 12, sm: 6, md: 3 }}>
              <Card withBorder p="md" radius="md">
                <Group justify="space-between">
                  <div>
                    <Text c="dimmed" size="sm" fw={500}>Открытые</Text>
                    <Text fw={700} size="xl" c="yellow">{stats.open_tasks}</Text>
                  </div>
                  <IconCalendar size={24} color="yellow" />
                </Group>
              </Card>
            </Grid.Col>
            
            <Grid.Col span={{ base: 12, sm: 6, md: 3 }}>
              <Card withBorder p="md" radius="md">
                <Group justify="space-between">
                  <div>
                    <Text c="dimmed" size="sm" fw={500}>В работе</Text>
                    <Text fw={700} size="xl" c="blue">{stats.in_progress_tasks}</Text>
                  </div>
                  <IconTrendingUp size={24} color="blue" />
                </Group>
              </Card>
            </Grid.Col>
            
            <Grid.Col span={{ base: 12, sm: 6, md: 3 }}>
              <Card withBorder p="md" radius="md">
                <Group justify="space-between">
                  <div>
                    <Text c="dimmed" size="sm" fw={500}>Решенные</Text>
                    <Text fw={700} size="xl" c="green">{stats.resolved_tasks}</Text>
                  </div>
                  <IconChartBar size={24} color="green" />
                </Group>
              </Card>
            </Grid.Col>
          </Grid>

          {/* Графики */}
          <Grid>
            <Grid.Col span={{ base: 12, md: 6 }}>
              <Paper withBorder p="md" radius="md">
                <Title order={4} mb="md">Заявки по статусам</Title>
                <ResponsiveContainer width="100%" height={300}>
                  <PieChart>
                    <Pie
                      data={stats.tasks_by_status}
                      cx="50%"
                      cy="50%"
                      labelLine={false}
                      label={({ status, count }) => `${status}: ${count}`}
                      outerRadius={80}
                      fill="#8884d8"
                      dataKey="count"
                    >
                      {stats.tasks_by_status.map((_, index) => (
                        <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip />
                  </PieChart>
                </ResponsiveContainer>
              </Paper>
            </Grid.Col>
            
            <Grid.Col span={{ base: 12, md: 6 }}>
              <Paper withBorder p="md" radius="md">
                <Title order={4} mb="md">Заявки по приоритетам</Title>
                <ResponsiveContainer width="100%" height={300}>
                  <BarChart data={stats.tasks_by_priority}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey="priority" />
                    <YAxis />
                    <Tooltip />
                    <Bar dataKey="count" fill="#8884d8" />
                  </BarChart>
                </ResponsiveContainer>
              </Paper>
            </Grid.Col>
          </Grid>

          {/* Временная динамика */}
          <Paper withBorder p="md" radius="md">
            <Title order={4} mb="md">Динамика заявок</Title>
            <ResponsiveContainer width="100%" height={300}>
              <LineChart data={stats.tasks_timeline}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="date" />
                <YAxis />
                <Tooltip />
                <Legend />
                <Line type="monotone" dataKey="count" stroke="#8884d8" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </Paper>

          {/* Категории заявок */}
          <Paper withBorder p="md" radius="md">
            <Title order={4} mb="md">Заявки по категориям</Title>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={stats.tasks_by_category} layout="horizontal">
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis type="number" />
                <YAxis dataKey="category" type="category" width={100} />
                <Tooltip />
                <Bar dataKey="count" fill="#82ca9d" />
              </BarChart>
            </ResponsiveContainer>
          </Paper>
        </>
      )}
    </Stack>
  )
}
