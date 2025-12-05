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
  Menu
} from '@mantine/core'
import { IconPlus, IconEye, IconEdit, IconFilter, IconSearch, IconDots, IconMapPin, IconBuilding, IconAlertCircle, IconTrash, IconSubtask } from '@tabler/icons-react'
import { locationsApi } from '../services/api'

interface Location {
  id: string
  name: string
  full_path?: string
  type: string
  parent_id?: string
  is_active: boolean
  created_at: string
  children?: Location[]
}

const API_BASE = (import.meta as any).env?.VITE_API_URL || 'http://localhost:8000'

export function LocationsPage() {
  const [locations, setLocations] = useState<Location[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [selectedLocation, setSelectedLocation] = useState<Location | null>(null)
  const [showViewModal, setShowViewModal] = useState(false)
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [showEditModal, setShowEditModal] = useState(false)
  const [showAddChildModal, setShowAddChildModal] = useState(false)
  const [showDeleteConfirm, setShowDeleteConfirm] = useState<null | string>(null)
  const [formName, setFormName] = useState('')
  const [formType, setFormType] = useState<string>('room')
  const [formParentId, setFormParentId] = useState<string | undefined>(undefined)
  const [formDescription, setFormDescription] = useState<string>('')
  const [searchQuery, setSearchQuery] = useState('')
  const [typeFilter, setTypeFilter] = useState<string>('all')
  const [statusFilter, setStatusFilter] = useState<string>('all')
  const [currentPage, setCurrentPage] = useState(1)
  const [totalPages, setTotalPages] = useState(1)

  const loadLocations = async () => {
    try {
      setLoading(true)
      setError(null)
      
      const params = new URLSearchParams({
        limit: '25',
        skip: String((currentPage - 1) * 25)
      })
      
      if (typeFilter !== 'all') params.append('location_type', typeFilter)
      if (statusFilter !== 'all') params.append('is_active', statusFilter)
      if (searchQuery) params.append('search', searchQuery)

      const response = await fetch(`${API_BASE}/api/v1/locations?${params}`, {
        headers: {
          'Authorization': 'Bearer internal-secret-token',
          'X-User-ID': 'internal'
        }
      })
      
      if (response.ok) {
        const data = await response.json()
        setLocations(Array.isArray(data) ? data : [])
        setTotalPages(Math.ceil((data?.total || data?.length || 0) / 25))
      } else {
        setError('Ошибка загрузки помещений')
      }
    } catch (err) {
      setError('Ошибка подключения к серверу')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadLocations()
  }, [currentPage, typeFilter, statusFilter])

  const getTypeColor = (type: string) => {
    switch (type.toLowerCase()) {
      case 'building': return 'blue'
      case 'floor': return 'green'
      case 'room': return 'orange'
      case 'zone': return 'purple'
      default: return 'gray'
    }
  }

  const getTypeText = (type: string) => {
    switch (type.toLowerCase()) {
      case 'building': return 'Здание'
      case 'floor': return 'Этаж'
      case 'room': return 'Комната'
      case 'zone': return 'Зона'
      default: return type
    }
  }

  const filteredLocations = locations.filter(location =>
    location.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
    (location.full_path && location.full_path.toLowerCase().includes(searchQuery.toLowerCase()))
  )

  const openCreate = () => {
    setFormName('')
    setFormType('room')
    setFormParentId(undefined)
    setFormDescription('')
    setShowCreateModal(true)
  }

  const openEdit = (loc: Location) => {
    setSelectedLocation(loc)
    setFormName(loc.name)
    setFormType(loc.type)
    setFormParentId(loc.parent_id)
    setFormDescription('')
    setShowEditModal(true)
  }

  const openAddChild = (parent: Location) => {
    setSelectedLocation(parent)
    setFormName('')
    setFormType('room')
    setFormParentId(parent.id)
    setFormDescription('')
    setShowAddChildModal(true)
  }

  const handleCreate = async () => {
    try {
      setLoading(true)
      await locationsApi.createLocation({ name: formName, type: formType as any, parent_id: formParentId, description: formDescription })
      setShowCreateModal(false)
      await loadLocations()
    } catch (e) {
      setError('Не удалось создать помещение')
    } finally {
      setLoading(false)
    }
  }

  const handleEdit = async () => {
    if (!selectedLocation) return
    try {
      setLoading(true)
      await locationsApi.updateLocation(selectedLocation.id, { name: formName, description: formDescription })
      setShowEditModal(false)
      await loadLocations()
    } catch (e) {
      setError('Не удалось обновить помещение')
    } finally {
      setLoading(false)
    }
  }

  const handleAddChild = async () => {
    try {
      setLoading(true)
      await locationsApi.createLocation({ name: formName, type: formType as any, parent_id: formParentId, description: formDescription })
      setShowAddChildModal(false)
      await loadLocations()
    } catch (e) {
      setError('Не удалось добавить подразделение')
    } finally {
      setLoading(false)
    }
  }

  const handleDelete = async (id: string) => {
    try {
      setLoading(true)
      await locationsApi.deleteLocation(id)
      setShowDeleteConfirm(null)
      await loadLocations()
    } catch (e) {
      setError('Не удалось удалить помещение')
    } finally {
      setLoading(false)
    }
  }

  if (loading) {
    return (
      <Center h={400}>
        <Stack align="center" gap="md">
          <Loader size="lg" />
          <Text>Загрузка помещений...</Text>
        </Stack>
      </Center>
    )
  }

  return (
    <Stack gap="md">
      <Group justify="space-between">
        <Title order={2}>Управление помещениями</Title>
        <Button leftSection={<IconPlus size={16} />} onClick={openCreate}>
          Добавить помещение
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
              placeholder="Поиск помещений..."
              leftSection={<IconSearch size={16} />}
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              style={{ flex: 1 }}
            />
            <Select
              placeholder="Тип"
              data={[
                { value: 'all', label: 'Все типы' },
                { value: 'building', label: 'Здание' },
                { value: 'floor', label: 'Этаж' },
                { value: 'room', label: 'Комната' },
                { value: 'zone', label: 'Зона' }
              ]}
              value={typeFilter}
              onChange={(value) => setTypeFilter(value || 'all')}
            />
            <Select
              placeholder="Статус"
              data={[
                { value: 'all', label: 'Все статусы' },
                { value: 'true', label: 'Активные' },
                { value: 'false', label: 'Неактивные' }
              ]}
              value={statusFilter}
              onChange={(value) => setStatusFilter(value || 'all')}
            />
            <Button variant="outline" onClick={loadLocations}>
              <IconFilter size={16} />
            </Button>
          </Flex>

          <Table>
            <Table.Thead>
              <Table.Tr>
                <Table.Th>Название</Table.Th>
                <Table.Th>Путь</Table.Th>
                <Table.Th>Тип</Table.Th>
                <Table.Th>Статус</Table.Th>
                <Table.Th>Создано</Table.Th>
                <Table.Th>Действия</Table.Th>
              </Table.Tr>
            </Table.Thead>
            <Table.Tbody>
              {filteredLocations.map((location) => (
                <Table.Tr key={location.id}>
                  <Table.Td>
                    <Group gap="sm">
                      <IconMapPin size={16} />
                      <Text fw={500}>{location.name}</Text>
                    </Group>
                  </Table.Td>
                  <Table.Td>
                    <Text size="sm" c="dimmed">{location.full_path || location.name}</Text>
                  </Table.Td>
                  <Table.Td>
                    <Badge color={getTypeColor(location.type)} variant="light">
                      {getTypeText(location.type)}
                    </Badge>
                  </Table.Td>
                  <Table.Td>
                    <Badge color={location.is_active ? 'green' : 'gray'} variant="outline">
                      {location.is_active ? 'Активно' : 'Неактивно'}
                    </Badge>
                  </Table.Td>
                  <Table.Td>
                    {new Date(location.created_at).toLocaleDateString('ru-RU')}
                  </Table.Td>
                  <Table.Td>
                    <Group gap="xs">
                      <ActionIcon
                        variant="subtle"
                        onClick={() => {
                          setSelectedLocation(location)
                          setShowViewModal(true)
                        }}
                      >
                        <IconEye size={16} />
                      </ActionIcon>
                      <ActionIcon variant="subtle" onClick={() => openEdit(location)}>
                        <IconEdit size={16} />
                      </ActionIcon>
                      <Menu shadow="md" width={200}>
                        <Menu.Target>
                          <ActionIcon variant="subtle">
                            <IconDots size={16} />
                          </ActionIcon>
                        </Menu.Target>
                        <Menu.Dropdown>
                          <Menu.Item leftSection={<IconEdit size={14} />} onClick={() => openEdit(location)}>Изменить</Menu.Item>
                          <Menu.Item leftSection={<IconSubtask size={14} />} onClick={() => openAddChild(location)}>Добавить подразделение</Menu.Item>
                          <Menu.Divider />
                          <Menu.Item color="red" leftSection={<IconTrash size={14} />} onClick={() => setShowDeleteConfirm(location.id)}>Удалить</Menu.Item>
                        </Menu.Dropdown>
                      </Menu>
                    </Group>
                  </Table.Td>
                </Table.Tr>
              ))}
            </Table.Tbody>
          </Table>

          {filteredLocations.length === 0 && (
            <Center p="xl">
              <Text c="dimmed">Помещения не найдены</Text>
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

      {/* Модальное окно просмотра помещения */}
      <Modal
        opened={showViewModal}
        onClose={() => setShowViewModal(false)}
        title="Детали помещения"
        size="lg"
      >
        {selectedLocation && (
          <Stack gap="md">
            <Group>
              <IconBuilding size={24} />
              <div>
                <Title order={3}>{selectedLocation.name}</Title>
                <Text c="dimmed">{selectedLocation.full_path}</Text>
              </div>
            </Group>
            
            <Stack gap="xs">
              <Text><strong>Тип:</strong> {getTypeText(selectedLocation.type)}</Text>
              <Text><strong>Статус:</strong> {selectedLocation.is_active ? 'Активно' : 'Неактивно'}</Text>
              <Text><strong>Создано:</strong> {new Date(selectedLocation.created_at).toLocaleString('ru-RU')}</Text>
            </Stack>
          </Stack>
        )}
      </Modal>

      {/* Создание помещения */}
      <Modal opened={showCreateModal} onClose={() => setShowCreateModal(false)} title="Добавить помещение">
        <Stack gap="md">
          <TextInput label="Название" value={formName} onChange={(e) => setFormName(e.target.value)} required />
          <Select
            label="Тип"
            data={[
              { value: 'building', label: 'Здание' },
              { value: 'floor', label: 'Этаж' },
              { value: 'room', label: 'Комната' },
              { value: 'area', label: 'Зона' },
              { value: 'campus', label: 'Кампус' },
            ]}
            value={formType}
            onChange={(v) => setFormType(v || 'room')}
            required
          />
          <TextInput label="Родительский ID (опционально)" value={formParentId || ''} onChange={(e) => setFormParentId(e.target.value || undefined)} />
          <TextInput label="Описание" value={formDescription} onChange={(e) => setFormDescription(e.target.value)} />
          <Group justify="flex-end">
            <Button onClick={handleCreate} disabled={!formName}>Создать</Button>
          </Group>
        </Stack>
      </Modal>

      {/* Редактирование помещения */}
      <Modal opened={showEditModal} onClose={() => setShowEditModal(false)} title="Изменить помещение">
        <Stack gap="md">
          <TextInput label="Название" value={formName} onChange={(e) => setFormName(e.target.value)} required />
          <TextInput label="Описание" value={formDescription} onChange={(e) => setFormDescription(e.target.value)} />
          <Group justify="flex-end">
            <Button onClick={handleEdit} disabled={!formName}>Сохранить</Button>
          </Group>
        </Stack>
      </Modal>

      {/* Добавить подразделение */}
      <Modal opened={showAddChildModal} onClose={() => setShowAddChildModal(false)} title="Добавить подразделение">
        <Stack gap="md">
          <TextInput label="Название" value={formName} onChange={(e) => setFormName(e.target.value)} required />
          <Select
            label="Тип"
            data={[
              { value: 'floor', label: 'Этаж' },
              { value: 'room', label: 'Комната' },
              { value: 'area', label: 'Зона' },
            ]}
            value={formType}
            onChange={(v) => setFormType(v || 'room')}
            required
          />
          <TextInput label="Родитель" value={formParentId || ''} disabled />
          <Group justify="flex-end">
            <Button onClick={handleAddChild} disabled={!formName}>Добавить</Button>
          </Group>
        </Stack>
      </Modal>

      {/* Подтверждение удаления */}
      <Modal opened={!!showDeleteConfirm} onClose={() => setShowDeleteConfirm(null)} title="Удалить помещение?">
        <Stack gap="md">
          <Text>Это действие нельзя отменить.</Text>
          <Group justify="flex-end">
            <Button variant="default" onClick={() => setShowDeleteConfirm(null)}>Отмена</Button>
            <Button color="red" onClick={() => showDeleteConfirm && handleDelete(showDeleteConfirm)}>Удалить</Button>
          </Group>
        </Stack>
      </Modal>
    </Stack>
  )
}
