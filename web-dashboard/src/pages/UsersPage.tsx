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
  Avatar
} from '@mantine/core'
import { IconPlus, IconEye, IconEdit, IconFilter, IconSearch, IconDots, IconUser, IconAlertCircle } from '@tabler/icons-react'
import { usersApi } from '../services/api'
import type { UserRole } from '../types'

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
  created_at: string
}

const API_BASE = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000'

export function UsersPage() {
  const [users, setUsers] = useState<User[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedUser, setSelectedUser] = useState<User | null>(null)
  // const [showModal, setShowModal] = useState(false)
  const [showViewModal, setShowViewModal] = useState(false)
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [formUsername, setFormUsername] = useState('')
  const [formEmail, setFormEmail] = useState('')
  const [formFullName, setFormFullName] = useState('')
  const [formRole, setFormRole] = useState<UserRole>('employee')
  const [formDepartment, setFormDepartment] = useState('')
  const [searchQuery, setSearchQuery] = useState('')
  const [roleFilter, setRoleFilter] = useState<string>('all')
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [currentPage, setCurrentPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)

  const loadUsers = async () => {
    try {
      setLoading(true)
      setError(null)
      
      const params = new URLSearchParams({
        limit: '25',
        skip: String((currentPage - 1) * 25)
      })
      
      if (roleFilter !== 'all') params.append('role', roleFilter)
      if (statusFilter !== 'all') params.append('status', statusFilter)
      if (searchQuery) params.append('search', searchQuery)

      const response = await fetch(`${API_BASE}/api/v1/users?${params}`, {
        headers: {
          'Authorization': 'Bearer internal-secret-token',
          'X-User-ID': 'internal'
        }
      })
      
      if (response.ok) {
        const data = await response.json()
        setUsers(Array.isArray(data) ? data : [])
        setTotalPages(Math.ceil((data?.total || data?.length || 0) / 25))
      } else {
        setError('Ошибка загрузки пользователей')
      }
    } catch (err) {
      setError('Ошибка подключения к серверу')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadUsers()
  }, [currentPage, roleFilter, statusFilter])

  const getRoleColor = (role: string) => {
    switch (role.toLowerCase()) {
      case 'admin': return 'red'
      case 'dispatcher': return 'blue'
      case 'executor': return 'green'
      case 'employee': return 'gray'
      default: return 'gray'
    }
  }

  const getRoleText = (role: string) => {
    switch (role.toLowerCase()) {
      case 'admin': return 'Администратор'
      case 'dispatcher': return 'Диспетчер'
      case 'executor': return 'Исполнитель'
      case 'employee': return 'Сотрудник'
      default: return role
    }
  }

  const getStatusColor = (status: string) => {
    switch (status.toLowerCase()) {
      case 'active': return 'green'
      case 'inactive': return 'gray'
      case 'blocked': return 'red'
      default: return 'gray'
    }
  }

  const filteredUsers = users.filter(user =>
    user.username.toLowerCase().includes(searchQuery.toLowerCase()) ||
    user.email.toLowerCase().includes(searchQuery.toLowerCase()) ||
    (user.full_name && user.full_name.toLowerCase().includes(searchQuery.toLowerCase()))
  )

  if (loading) {
    return (
      <Center h={400}>
        <Stack align="center" gap="md">
          <Loader size="lg" />
          <Text>Загрузка пользователей...</Text>
        </Stack>
      </Center>
    )
  }

  return (
    <Stack gap="md">
      <Group justify="space-between">
        <Title order={2}>Управление пользователями</Title>
        <Button leftSection={<IconPlus size={16} />} onClick={() => setShowCreateModal(true)}>
          Добавить пользователя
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
              placeholder="Поиск пользователей..."
              leftSection={<IconSearch size={16} />}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{ flex: 1 }}
            />
            <Select
              placeholder="Роль"
              data={[
                { value: 'all', label: 'Все роли' },
                { value: 'admin', label: 'Администратор' },
                { value: 'dispatcher', label: 'Диспетчер' },
                { value: 'executor', label: 'Исполнитель' },
                { value: 'employee', label: 'Сотрудник' }
              ]}
              value={roleFilter}
              onChange={(value) => setRoleFilter(value || 'all')}
            />
            <Select
              placeholder="Статус"
              data={[
                { value: 'all', label: 'Все статусы' },
                { value: 'active', label: 'Активные' },
                { value: 'inactive', label: 'Неактивные' },
                { value: 'blocked', label: 'Заблокированные' }
              ]}
              value={statusFilter}
              onChange={(value) => setStatusFilter(value || 'all')}
            />
            <Button variant="outline" onClick={loadUsers}>
              <IconFilter size={16} />
            </Button>
          </Flex>

          <Table>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Пользователь</Table.Th>
                <Table.Th>Email</Table.Th>
                <Table.Th>Роль</Table.Th>
                <Table.Th>Отдел</Table.Th>
                <Table.Th>Статус</Table.Th>
                <Table.Th>Создан</Table.Th>
                <Table.Th>Действия</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {filteredUsers.map((user) => (
                <Table.Tr key={user.id}>
                  <Table.Td>
                    <Group gap="sm">
                      <Avatar size="sm" color="blue">
                        <IconUser size={16} />
                      </Avatar>
                      <div>
                        <Text fw={500}>{user.full_name || user.username}</Text>
                        <Text size="sm" c="dimmed">@{user.username}</Text>
                      </div>
                    </Group>
                  </Table.Td>
                  <Table.Td>{user.email}</Table.Td>
                  <Table.Td>
                    <Badge color={getRoleColor(user.role)} variant="light">
                      {getRoleText(user.role)}
                    </Badge>
                  </Table.Td>
                  <Table.Td>{user.department || 'Не указан'}</Table.Td>
                  <Table.Td>
                    <Badge color={getStatusColor(user.status)} variant="outline">
                      {user.status}
                    </Badge>
                  </Table.Td>
                  <Table.Td>
                    {new Date(user.created_at).toLocaleDateString('ru-RU')}
                  </Table.Td>
                  <Table.Td>
                    <Group gap="xs">
                      <ActionIcon
                        variant="subtle"
                        onClick={() => {
                          setSelectedUser(user)
                          setShowViewModal(true)
                        }}
                      >
                        <IconEye size={16} />
                      </ActionIcon>
                      <ActionIcon variant="subtle" onClick={async () => {
                        // Пример изменения роли на executor
                        try {
                          await usersApi.updateUser(user.id, { role: 'executor' as any })
                          await loadUsers()
                        } catch {}
                      }}>
                        <IconEdit size={16} />
                      </ActionIcon>
                      <Menu shadow="md" width={200}>
                        <Menu.Target>
                          <ActionIcon variant="subtle">
                            <IconDots size={16} />
                          </ActionIcon>
                        </Menu.Target>
                        <Menu.Dropdown>
                          <Menu.Item onClick={async () => { await usersApi.updateUser(user.id, { role: 'executor' as any }); await loadUsers(); }}>Изменить роль</Menu.Item>
                          <Menu.Item>Заблокировать</Menu.Item>
                          <Menu.Divider />
                          <Menu.Item color="red" onClick={async () => { await usersApi.deleteUser(user.id); await loadUsers(); }}>Удалить</Menu.Item>
                        </Menu.Dropdown>
                      </Menu>
                    </Group>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>

          {filteredUsers.length === 0 && (
            <Center p="xl">
              <Text c="dimmed">Пользователи не найдены</Text>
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

      {/* Модальное окно просмотра пользователя */}
      <Modal
        opened={showViewModal}
        onClose={() => setShowViewModal(false)}
        title="Детали пользователя"
        size="lg"
      >
        {selectedUser && (
          <Stack gap="md">
            <Group>
              <Avatar size="lg" color="blue">
                <IconUser size={24} />
              </Avatar>
              <div>
                <Title order={3}>{selectedUser.full_name || selectedUser.username}</Title>
                <Text c="dimmed">@{selectedUser.username}</Text>
              </div>
            </Group>
            
            <Stack gap="xs">
              <Text><strong>Email:</strong> {selectedUser.email}</Text>
              <Text><strong>Роль:</strong> {getRoleText(selectedUser.role)}</Text>
              <Text><strong>Отдел:</strong> {selectedUser.department || 'Не указан'}</Text>
              <Text><strong>Статус:</strong> {selectedUser.status}</Text>
              <Text><strong>Создан:</strong> {new Date(selectedUser.created_at).toLocaleString('ru-RU')}</Text>
            </Stack>
          </Stack>
        )}
      </Modal>

      {/* Создание пользователя */}
      <Modal opened={showCreateModal} onClose={() => setShowCreateModal(false)} title="Добавить пользователя">
        <Stack gap="md">
          <TextInput label="Логин" value={formUsername} onChange={(e) => setFormUsername(e.target.value)} required />
          <TextInput label="Email" value={formEmail} onChange={(e) => setFormEmail(e.target.value)} required />
          <TextInput label="ФИО" value={formFullName} onChange={(e) => setFormFullName(e.target.value)} />
          <Select
            label="Роль"
            data={[
              { value: 'employee', label: 'Сотрудник' },
              { value: 'executor', label: 'Исполнитель' },
              { value: 'dispatcher', label: 'Диспетчер' },
              { value: 'admin', label: 'Администратор' },
            ]}
            value={formRole}
            onChange={(v) => setFormRole((v as UserRole) || 'employee')}
          />
          <TextInput label="Отдел" value={formDepartment} onChange={(e) => setFormDepartment(e.target.value)} />
          <Group justify="flex-end">
            <Button onClick={async () => {
              try {
                await usersApi.createUser({ username: formUsername, email: formEmail, full_name: formFullName, role: formRole as UserRole, department: formDepartment || undefined })
                setShowCreateModal(false)
                setFormUsername(''); setFormEmail(''); setFormFullName(''); setFormDepartment(''); setFormRole('employee')
                await loadUsers()
              } catch (e) {
                setError('Не удалось создать пользователя')
              }
            }} disabled={!formUsername || !formEmail}>Создать</Button>
          </Group>
        </Stack>
      </Modal>
    </Stack>
  )
}
