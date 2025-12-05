import { useEffect, useMemo, useState } from 'react'
import { Container, Stack, Group, Title, Text, Button, Card, Badge, TextInput, Select, Textarea, Loader, Center, Paper, SimpleGrid, ActionIcon, Modal, FileInput, Chip, Flex, ThemeIcon, Alert, Progress } from '@mantine/core'
import { IconPlus, IconEye, IconUpload, IconCheck, IconClock, IconAlertCircle, IconRefresh, IconFile } from '@tabler/icons-react'

declare global {
  interface Window {
    Telegram: any
  }
}

type Status = 'OPEN' | 'IN_PROGRESS' | 'RESOLVED' | 'CLOSED' | 'REJECTED'
type Priority = 'LOW' | 'MEDIUM' | 'HIGH' | 'CRITICAL'

interface Task {
  id: string
  title: string
  description: string
  status: Status
  priority: Priority
  category: string
  created_at: string
  assigned_to?: string
  attachments?: string[]
}

const API_BASE_URL = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000'
const INTERNAL_TOKEN = (import.meta as any).env?.VITE_INTERNAL_TOKEN || ''

export function MiniAppPage() {
  const [loading, setLoading] = useState(true)
  const [tasks, setTasks] = useState<Task[]>([])
  const [error, setError] = useState<string | null>(null)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [category, setCategory] = useState<string | null>(null)
  const [priority, setPriority] = useState<Priority>('MEDIUM')
  const [attachments, setAttachments] = useState<File[]>([])
  const [selectedTask, setSelectedTask] = useState<Task | null>(null)
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [showTaskModal, setShowTaskModal] = useState(false)
  const [uploading, setUploading] = useState(false)

  const tg = useMemo(() => window.Telegram?.WebApp, [])
  const userId = tg?.initDataUnsafe?.user?.id as number | undefined

  const apiFetch = async (path: string, options?: RequestInit) => {
    const headers = new Headers(options?.headers)
    if (INTERNAL_TOKEN) headers.set('Authorization', `Bearer ${INTERNAL_TOKEN}`)
    if (userId) headers.set('X-User-ID', String(userId))
    const res = await fetch(`${API_BASE_URL}/api/v1${path}`, {
      ...options,
      headers,
    })
    if (res.status === 307 || res.status === 308) {
      const loc = res.headers.get('location')
      if (loc) {
        return fetch(loc, { ...options, headers })
      }
    }
    return res
  }

  const loadMyTasks = async () => {
    try {
      setLoading(true)
      setError(null)
      if (!userId) {
        setError('Не удалось определить пользователя Telegram')
        return
      }
      const res = await apiFetch(`/tasks/user/${userId}`)
      if (!res.ok) throw new Error('Ошибка получения заявок')
      const data = await res.json()
      // Убеждаемся, что это массив
      const tasksArray = Array.isArray(data) ? data : []
      setTasks(tasksArray)
    } catch (e: any) {
      setError(e.message || 'Ошибка')
    } finally {
      setLoading(false)
    }
  }

  const uploadFile = async (file: File): Promise<string | null> => {
    try {
      const formData = new FormData()
      formData.append('file', file)
      formData.append('task_id', 'temp') // Временный ID
      
      const res = await apiFetch('/files', {
        method: 'POST',
        body: formData,
      })
      
      if (res.ok) {
        const data = await res.json()
        return data.file_id
      }
      return null
    } catch (error) {
      console.error('Upload error:', error)
      return null
    }
  }

  const createTask = async () => {
    if (!title || !category) return
    
    setUploading(true)
    try {
      // Загружаем файлы если есть
      const uploadedFiles: string[] = []
      for (const file of attachments) {
        const fileId = await uploadFile(file)
        if (fileId) uploadedFiles.push(fileId)
      }
      
      const payload = {
        title,
        description,
        category,
        priority,
        location_id: 'default', // Временное значение
        attachments: uploadedFiles,
      }
      
      const res = await apiFetch('/tasks', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload),
      })
      
      if (res.ok) {
        setTitle('')
        setDescription('')
        setCategory(null)
        setPriority('MEDIUM')
        setAttachments([])
        setShowCreateModal(false)
        await loadMyTasks()
        tg?.showPopup({ title: 'Успех', message: 'Заявка создана', buttons: [{ type: 'ok' }] })
      } else {
        let msg = 'Не удалось создать заявку'
        try { msg = await res.text() } catch {}
        tg?.showPopup({ title: 'Ошибка', message: msg, buttons: [{ type: 'ok' }] })
      }
    } finally {
      setUploading(false)
    }
  }

  const getStatusColor = (status: Status) => {
    switch (status) {
      case 'OPEN': return 'yellow'
      case 'IN_PROGRESS': return 'blue'
      case 'RESOLVED': return 'green'
      case 'CLOSED': return 'gray'
      case 'REJECTED': return 'red'
      default: return 'gray'
    }
  }

  const getStatusText = (status: Status) => {
    switch (status) {
      case 'OPEN': return 'Открыта'
      case 'IN_PROGRESS': return 'В работе'
      case 'RESOLVED': return 'Решена'
      case 'CLOSED': return 'Закрыта'
      case 'REJECTED': return 'Отклонена'
      default: return status
    }
  }

  const getPriorityColor = (priority: Priority) => {
    switch (priority) {
      case 'LOW': return 'green'
      case 'MEDIUM': return 'blue'
      case 'HIGH': return 'orange'
      case 'CRITICAL': return 'red'
      default: return 'gray'
    }
  }

  const getPriorityText = (priority: Priority) => {
    switch (priority) {
      case 'LOW': return 'Низкий'
      case 'MEDIUM': return 'Средний'
      case 'HIGH': return 'Высокий'
      case 'CRITICAL': return 'Критический'
      default: return priority
    }
  }

  const filteredTasks = tasks.filter(task => 
    statusFilter === 'all' || task.status === statusFilter
  )

  useEffect(() => {
    try { tg?.expand?.() } catch {}
    loadMyTasks()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [userId])

  if (loading) {
    return (
      <Center style={{ height: '100vh' }}>
        <Stack gap="md" align="center">
          <Loader size="lg" />
          <Text>Загрузка...</Text>
        </Stack>
      </Center>
    )
  }

  return (
    <Container size="sm" px="md" py="md">
      <Stack gap="lg">
        {/* Заголовок с градиентом */}
        <Paper withBorder p="lg" radius="md" style={{ 
          background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
          color: 'white'
        }}>
          <Group justify="space-between" align="center">
            <div>
              <Title order={2} size="h2" c="white">🏢 Smart Helpdesk</Title>
              <Text size="sm" c="rgba(255,255,255,0.8)">
                Мини-приложение для заявок
              </Text>
            </div>
            <ActionIcon 
              variant="white" 
              color="dark"
              size="lg"
              onClick={() => setShowCreateModal(true)}
            >
              <IconPlus size={20} />
            </ActionIcon>
          </Group>
        </Paper>

        {/* Статистика */}
        <SimpleGrid cols={2} spacing="md">
          <Paper withBorder p="md" radius="md" style={{ background: 'linear-gradient(135deg, #e3f2fd 0%, #ffffff 100%)' }}>
            <Group>
              <ThemeIcon color="blue" size="lg" radius="md">
                <IconClock size={20} />
              </ThemeIcon>
              <div>
                <Text c="dimmed" size="sm" fw={500}>Всего заявок</Text>
                <Title order={3} c="blue">{tasks.length}</Title>
              </div>
            </Group>
          </Paper>
          
          <Paper withBorder p="md" radius="md" style={{ background: 'linear-gradient(135deg, #e8f5e9 0%, #ffffff 100%)' }}>
            <Group>
              <ThemeIcon color="green" size="lg" radius="md">
                <IconCheck size={20} />
              </ThemeIcon>
              <div>
                <Text c="dimmed" size="sm" fw={500}>Решенных</Text>
                <Title order={3} c="green">{tasks.filter(t => t.status === 'RESOLVED' || t.status === 'CLOSED').length}</Title>
              </div>
            </Group>
          </Paper>
        </SimpleGrid>

        {/* Фильтры */}
        <Paper withBorder p="sm" radius="md" style={{ backgroundColor: '#f8f9fa' }}>
          <Stack gap="sm">
            <Text size="sm" fw={500}>Фильтр по статусу:</Text>
            <Chip.Group value={statusFilter} onChange={(value) => setStatusFilter(Array.isArray(value) ? value[0] : value)}>
              <Flex gap="xs" wrap="wrap">
                <Chip value="all">Все</Chip>
                <Chip value="OPEN">Открытые</Chip>
                <Chip value="IN_PROGRESS">В работе</Chip>
                <Chip value="RESOLVED">Решенные</Chip>
                <Chip value="CLOSED">Закрытые</Chip>
              </Flex>
            </Chip.Group>
          </Stack>
        </Paper>

        {/* Кнопка создания */}
        <Button 
          fullWidth 
          size="lg" 
          leftSection={<IconPlus size={20} />}
          onClick={() => setShowCreateModal(true)}
          style={{ 
            background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
            border: 'none'
          }}
        >
          Создать новую заявку
        </Button>

        {/* Список заявок */}
        <Stack gap="md">
          <Group justify="space-between">
            <Title order={4}>Мои заявки</Title>
            <ActionIcon variant="outline" onClick={loadMyTasks}>
              <IconRefresh size={16} />
            </ActionIcon>
          </Group>
          
          {error && (
            <Alert icon={<IconAlertCircle size={16} />} title="Ошибка" color="red">
              {error}
            </Alert>
          )}
          
          <Stack gap="sm">
            {Array.isArray(filteredTasks) && filteredTasks.map((task) => (
              <Card key={task.id} withBorder p="md" radius="md" style={{ 
                borderLeft: `4px solid ${getStatusColor(task.status) === 'yellow' ? '#ffa500' : 
                  getStatusColor(task.status) === 'blue' ? '#1976d2' : 
                  getStatusColor(task.status) === 'green' ? '#4caf50' : '#9e9e9e'}`
              }}>
                <Stack gap="sm">
                  <Group justify="space-between">
                    <Title order={5}>{task.title}</Title>
                    <Group gap="xs">
                      <Badge color={getStatusColor(task.status)} variant="light">
                        {getStatusText(task.status)}
                      </Badge>
                      <Badge size="sm" variant="outline" color={getPriorityColor(task.priority)}>
                        {getPriorityText(task.priority)}
                      </Badge>
                    </Group>
                  </Group>
                  
                  <Text size="sm" c="dimmed" lineClamp={2}>{task.description}</Text>
                  
                  <Group gap="xs" wrap="wrap">
                    <Badge size="sm" variant="outline">Категория: {task.category}</Badge>
                    {task.assigned_to && (
                      <Badge size="sm" variant="outline" color="blue">
                        Назначено: {task.assigned_to}
                      </Badge>
                    )}
                    {task.attachments && task.attachments.length > 0 && (
                      <Badge size="sm" variant="outline" color="green">
                        Файлов: {task.attachments.length}
                      </Badge>
                    )}
                  </Group>
                  
                  <Group justify="space-between">
                    <Text size="xs" c="dimmed">
                      Создано: {new Date(task.created_at).toLocaleString('ru-RU')}
                    </Text>
                    
                    <Button 
                      size="xs" 
                      variant="outline" 
                      leftSection={<IconEye size={12} />}
                      onClick={() => {
                        setSelectedTask(task)
                        setShowTaskModal(true)
                      }}
                    >
                      Подробнее
                    </Button>
                  </Group>
                </Stack>
              </Card>
            ))}
            
            {filteredTasks.length === 0 && (
              <Alert icon={<IconAlertCircle size={16} />} title="Заявок не найдено" color="blue">
                Создайте первую заявку, нажав кнопку "Создать новую заявку"
              </Alert>
            )}
          </Stack>
        </Stack>
      </Stack>

      {/* Модальное окно создания заявки */}
      <Modal
        opened={showCreateModal}
        onClose={() => setShowCreateModal(false)}
        title="Создать новую заявку"
        size="md"
      >
        <Stack gap="md">
          <TextInput
            label="Название заявки"
            placeholder="Краткое описание проблемы"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            required
          />
          
          <Textarea
            label="Описание"
            placeholder="Подробное описание проблемы"
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            minRows={3}
          />
          
          <Select
            label="Категория"
            placeholder="Выберите категорию"
            data={[
              { value: 'electrical', label: 'Электрика' },
              { value: 'plumbing', label: 'Сантехника' },
              { value: 'repair', label: 'Ремонтные работы' },
              { value: 'stationery', label: 'Канцелярия' },
              { value: 'cleaning', label: 'Бытовая химия/уборка' },
              { value: 'other', label: 'Другое' },
            ]}
            value={category}
            onChange={setCategory}
            required
          />
          
          <Select
            label="Приоритет"
            data={[
              { value: 'LOW', label: 'Низкий' },
              { value: 'MEDIUM', label: 'Средний' },
              { value: 'HIGH', label: 'Высокий' },
              { value: 'CRITICAL', label: 'Критический' },
            ]}
            value={priority}
            onChange={(value) => setPriority((value as Priority) || 'MEDIUM')}
          />
          
          <FileInput
            label="Прикрепить файлы"
            placeholder="Выберите файлы или фото"
            multiple
            accept="image/*,.pdf,.doc,.docx"
            value={attachments}
            onChange={setAttachments}
            leftSection={<IconUpload size={16} />}
          />
          
          {uploading && (
            <Progress value={100} animated />
          )}
          
          <Group justify="flex-end">
            <Button variant="outline" onClick={() => setShowCreateModal(false)}>
              Отмена
            </Button>
            <Button 
              onClick={createTask}
              disabled={!title || !category || uploading}
              loading={uploading}
            >
              Создать заявку
            </Button>
          </Group>
        </Stack>
      </Modal>

      {/* Модальное окно просмотра заявки */}
      <Modal
        opened={showTaskModal}
        onClose={() => setShowTaskModal(false)}
        title="Детали заявки"
        size="md"
      >
        {selectedTask && (
          <Stack gap="md">
            <Group justify="space-between">
              <Title order={4}>{selectedTask.title}</Title>
              <Group gap="xs">
                <Badge color={getStatusColor(selectedTask.status)}>
                  {getStatusText(selectedTask.status)}
                </Badge>
                <Badge color={getPriorityColor(selectedTask.priority)}>
                  {getPriorityText(selectedTask.priority)}
                </Badge>
              </Group>
            </Group>
            
            <Text size="sm" c="dimmed">
              <strong>Описание:</strong> {selectedTask.description}
            </Text>
            
            <Group gap="xs">
              <Badge variant="outline">Категория: {selectedTask.category}</Badge>
              {selectedTask.assigned_to && (
                <Badge variant="outline" color="blue">
                  Назначено: {selectedTask.assigned_to}
                </Badge>
              )}
            </Group>
            
            {selectedTask.attachments && selectedTask.attachments.length > 0 && (
              <div>
                <Text size="sm" fw={500} mb="xs">Прикрепленные файлы:</Text>
                <Group gap="xs">
                  {selectedTask.attachments.map((_, index) => (
                    <Badge key={index} variant="outline" color="green">
                      <IconFile size={12} /> Файл {index + 1}
                    </Badge>
                  ))}
                </Group>
              </div>
            )}
            
            <Text size="xs" c="dimmed">
              Создано: {new Date(selectedTask.created_at).toLocaleString('ru-RU')}
            </Text>
          </Stack>
        )}
      </Modal>
    </Container>
  )
}

export default MiniAppPage


