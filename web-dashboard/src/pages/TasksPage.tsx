import { useState, useEffect } from 'react'
import {
  Paper,
  Table,
  Text,
  Group,
  Button,
  TextInput,
  Select,
  Badge,
  ActionIcon,
  Modal,
  Stack,
  Title,
  Flex,
  Pagination,
  Loader,
  Center,
  Alert,
  Menu,
  Textarea
} from '@mantine/core'
import { IconPlus, IconEye, IconEdit, IconFilter, IconSearch, IconDots, IconAlertCircle } from '@tabler/icons-react'
import { tasksApi, usersApi } from '../services/api'
import type { Priority } from '../types'
// import { useAuth } from '../hooks/useAuth'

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

const API_BASE = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000'

export function TasksPage() {
  // const { user } = useAuth()
  const [tasks, setTasks] = useState<Task[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedTask, setSelectedTask] = useState<Task | null>(null)
  // const [showModal, setShowModal] = useState(false)
  const [showViewModal, setShowViewModal] = useState(false)
  const [showAssignModal, setShowAssignModal] = useState(false)
  const [showStatusModal, setShowStatusModal] = useState(false)
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [assignUserId, setAssignUserId] = useState<string>('')
  const [statusValue, setStatusValue] = useState<string>('in_progress')
  const [users, setUsers] = useState<{ value: string, label: string }[]>([])
  const [searchQuery, setSearchQuery] = useState('')
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [priorityFilter, setPriorityFilter] = useState<string>('all')
  const [currentPage, setCurrentPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)

  const loadTasks = async () => {
    try {
      setLoading(true)
      setError(null)
      
      const params = new URLSearchParams({
        limit: '25',
        skip: String((currentPage - 1) * 25)
      })
      
      if (statusFilter !== 'all') params.append('status', statusFilter)
      if (priorityFilter !== 'all') params.append('priority', priorityFilter)
      if (searchQuery) params.append('search', searchQuery)

      const response = await fetch(`${API_BASE}/api/v1/tasks?${params}`, {
        headers: {
          'Authorization': 'Bearer internal-secret-token',
          'X-User-ID': 'internal'
        }
      })
      
      if (response.ok) {
        const data = await response.json()
        setTasks(Array.isArray(data) ? data : [])
        setTotalPages(Math.ceil((data?.total || data?.length || 0) / 25))
      } else {
        setError('Ошибка загрузки заявок')
      }
    } catch (err) {
      setError('Ошибка подключения к серверу')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadTasks()
  }, [currentPage, statusFilter, priorityFilter])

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

  const openStatus = (task: Task) => {
    setSelectedTask(task)
    setStatusValue('in_progress')
    setShowStatusModal(true)
  }

  const handleAssign = async () => {
    if (!selectedTask || !assignUserId) return
    try {
      await tasksApi.assignTask(selectedTask.id, { assigned_to: assignUserId })
      setShowAssignModal(false)
      await loadTasks()
    } catch {}
  }

  const handleStatus = async () => {
    if (!selectedTask || !statusValue) return
    try {
      await tasksApi.updateTaskStatus(selectedTask.id, statusValue)
      setShowStatusModal(false)
      await loadTasks()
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

  const filteredTasks = tasks.filter(task =>
    task.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
    task.description.toLowerCase().includes(searchQuery.toLowerCase())
  )

  if (loading) {
    return (
      <Center h={400}>
        <Stack align="center" gap="md">
          <Loader size="lg" />
          <Text>Загрузка заявок...</Text>
        </Stack>
      </Center>
    )
  }

  return (
    <Stack gap="md">
      <Group justify="space-between">
        <Title order={2}>Управление заявками</Title>
        <Button leftSection={<IconPlus size={16} />} onClick={() => setShowCreateModal(true)}>
          Создать заявку
        </Button>
      </Group>

      {error && (
        <Alert icon={<IconAlertCircle size={16} />} color="red">
          {error}
        </Alert>
      )}

      <Paper withBorder p="md">
        <Stack gap="md">
          <Flex gap="md" align="end">
            <TextInput
              placeholder="Поиск заявок..."
              leftSection={<IconSearch size={16} />}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{ flex: 1 }}
            />
            <Select
              placeholder="Статус"
              data={[
                { value: 'all', label: 'Все статусы' },
                { value: 'open', label: 'Открытые' },
                { value: 'in_progress', label: 'В работе' },
                { value: 'resolved', label: 'Решенные' },
                { value: 'closed', label: 'Закрытые' }
              ]}
              value={statusFilter}
              onChange={(value) => setStatusFilter(value || 'all')}
            />
            <Select
              placeholder="Приоритет"
              data={[
                { value: 'all', label: 'Все приоритеты' },
                { value: 'low', label: 'Низкий' },
                { value: 'medium', label: 'Средний' },
                { value: 'high', label: 'Высокий' },
                { value: 'critical', label: 'Критический' }
              ]}
              value={priorityFilter}
              onChange={(value) => setPriorityFilter(value || 'all')}
            />
            <Button variant="outline" onClick={loadTasks}>
              <IconFilter size={16} />
            </Button>
          </Flex>

          <Table>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>ID</Table.Th>
                <Table.Th>Название</Table.Th>
                <Table.Th>Статус</Table.Th>
                <Table.Th>Приоритет</Table.Th>
                <Table.Th>Назначено</Table.Th>
                <Table.Th>Создано</Table.Th>
                <Table.Th>Действия</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {filteredTasks.map((task) => (
                <Table.Tr key={task.id}>
                  <Table.Td>#{task.id}</Table.Td>
                  <Table.Td>
                    <Text fw={500} lineClamp={1}>{task.title}</Text>
                    <Text size="sm" c="dimmed" lineClamp={1}>{task.description}</Text>
                  </Table.Td>
                  <Table.Td>
                    <Badge color={getStatusColor(task.status)} variant="light">
                      {getStatusText(task.status)}
                    </Badge>
                  </Table.Td>
                  <Table.Td>
                    <Badge color={getPriorityColor(task.priority)} variant="outline">
                      {task.priority}
                    </Badge>
                  </Table.Td>
                  <Table.Td>{task.assigned_to || 'Не назначено'}</Table.Td>
                  <Table.Td>
                    {new Date(task.created_at).toLocaleDateString('ru-RU')}
                  </Table.Td>
                  <Table.Td>
                    <Group gap="xs">
                      <ActionIcon
                        variant="subtle"
                        onClick={() => {
                          setSelectedTask(task)
                          setShowViewModal(true)
                        }}
                      >
                        <IconEye size={16} />
                      </ActionIcon>
                      <ActionIcon variant="subtle">
                        <IconEdit size={16} />
                      </ActionIcon>
                      <Menu shadow="md" width={200}>
                        <Menu.Target>
                          <ActionIcon variant="subtle">
                            <IconDots size={16} />
                          </ActionIcon>
                        </Menu.Target>
                        <Menu.Dropdown>
                          <Menu.Item onClick={() => openAssign(task)}>Назначить</Menu.Item>
                          <Menu.Item onClick={() => openStatus(task)}>Изменить статус</Menu.Item>
                          <Menu.Divider />
                          <Menu.Item color="red" onClick={async () => { await tasksApi.deleteTask(task.id); await loadTasks(); }}>Удалить</Menu.Item>
                        </Menu.Dropdown>
                      </Menu>
                    </Group>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>

          {filteredTasks.length === 0 && (
            <Center p="xl">
              <Text c="dimmed">Заявки не найдены</Text>
            </Center>
          )}

          {totalPages > 1 && (
            <Group justify="center" mt="md">
              <Pagination
                value={currentPage}
                onChange={setCurrentPage}
                total={totalPages}
              />
            </Group>
          )}
        </Stack>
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
          </Stack>
        )}
      </Modal>

      {/* Назначить исполнителя */}
      <Modal opened={showAssignModal} onClose={() => setShowAssignModal(false)} title="Назначить исполнителя">
        <Stack gap="md">
          <Select data={users} value={assignUserId} onChange={(v) => setAssignUserId(v || '')} placeholder="Выберите пользователя" />
          <Group justify="flex-end">
            <Button onClick={handleAssign} disabled={!assignUserId}>Назначить</Button>
          </Group>
        </Stack>
      </Modal>

      {/* Изменить статус */}
      <Modal opened={showStatusModal} onClose={() => setShowStatusModal(false)} title="Изменить статус">
        <Stack gap="md">
          <Select
            data={[
              { value: 'open', label: 'Открыта' },
              { value: 'in_progress', label: 'В работе' },
              { value: 'resolved', label: 'Решена' },
              { value: 'closed', label: 'Закрыта' },
            ]}
            value={statusValue}
            onChange={(v) => setStatusValue(v || 'in_progress')}
          />
          <Group justify="flex-end">
            <Button onClick={handleStatus}>Сохранить</Button>
          </Group>
        </Stack>
      </Modal>

      {/* Создать заявку */}
      <CreateTaskModal
        opened={showCreateModal}
        onClose={() => setShowCreateModal(false)}
        onCreated={async () => { setShowCreateModal(false); await loadTasks(); }}
      />
    </Stack>
  )
}

function CreateTaskModal({ opened, onClose, onCreated }: { opened: boolean; onClose: () => void; onCreated: () => void }) {
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [priority, setPriority] = useState<Priority>('MEDIUM')
  const [category, setCategory] = useState('other')
  const [locationId, setLocationId] = useState('default_room')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const handleCreate = async () => {
    try {
      setLoading(true)
      setError(null)
      // Backend ожидает: priority в нижнем регистре и обязательный location_id
      const payload = {
        title,
        description,
        priority: (priority || 'MEDIUM').toLowerCase(),
        category: category || 'other',
        location_id: locationId || 'default_room',
      } as any
      await tasksApi.createTask(payload) as any
      onCreated()
      setTitle(''); setDescription(''); setPriority('MEDIUM'); setCategory('Общее')
    } catch (e) {
      setError('Не удалось создать заявку')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Modal opened={opened} onClose={onClose} title="Создать заявку">
      <Stack gap="md">
        {error && (<Alert color="red">{error}</Alert>)}
        <TextInput label="Название" value={title} onChange={(e) => setTitle(e.target.value)} required />
        <Textarea label="Описание" value={description} onChange={(e) => setDescription(e.target.value)} minRows={3} />
        <Group grow>
          <Select
            label="Приоритет"
            data={[{ value: 'LOW', label: 'Низкий' }, { value: 'MEDIUM', label: 'Средний' }, { value: 'HIGH', label: 'Высокий' }, { value: 'CRITICAL', label: 'Критический' }]}
            value={priority}
            onChange={(v) => setPriority((v as Priority) || 'MEDIUM')}
          />
          <TextInput label="Категория" value={category} onChange={(e) => setCategory(e.target.value)} />
        </Group>
        <TextInput label="ID помещения (location_id)" value={locationId} onChange={(e) => setLocationId(e.target.value)} required />
        <Group justify="flex-end">
          <Button onClick={handleCreate} loading={loading} disabled={!title}>Создать</Button>
        </Group>
      </Stack>
    </Modal>
  )
}
