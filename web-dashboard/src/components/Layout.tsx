import { useState } from 'react'
import { AppShell, Text, Group, Button, Avatar, Menu, Burger, Stack, NavLink, Badge } from '@mantine/core'
import { IconDashboard, IconUsers, IconClipboardList, IconMapPin, IconChartBar, IconLogout, IconSettings, IconBell } from '@tabler/icons-react'
import { useAuth } from '../hooks/useAuth'

interface LayoutProps {
  children: React.ReactNode
}

export function Layout({ children }: LayoutProps) {
  const [opened, setOpened] = useState(false)
  const { user, logout } = useAuth()

  const navigation = [
    { label: 'Dashboard', icon: IconDashboard, href: '/' },
    { label: 'Заявки', icon: IconClipboardList, href: '/tasks' },
    { label: 'Пользователи', icon: IconUsers, href: '/users' },
    { label: 'Помещения', icon: IconMapPin, href: '/locations' },
    { label: 'Отчеты', icon: IconChartBar, href: '/reports' },
  ]

  return (
    <AppShell
      navbar={{
        width: 280,
        breakpoint: 'sm',
        collapsed: { mobile: !opened },
      }}
      header={{ height: 60 }}
      padding="md"
    >
      <AppShell.Header>
        <Group h="100%" px="md" justify="space-between">
          <Group>
            <Burger
              opened={opened}
              onClick={() => setOpened((o) => !o)}
              hiddenFrom="sm"
              size="sm"
            />
            <Text fw={700} size="lg">🏢 Smart Helpdesk</Text>
          </Group>
          
          <Group>
            <Button variant="subtle" leftSection={<IconBell size={16} />}>
              <Badge size="xs" color="red" variant="filled">3</Badge>
            </Button>
            
            <Menu shadow="md" width={200}>
              <Menu.Target>
                <Button variant="subtle" leftSection={<Avatar size="sm" />}>
                  {user?.full_name || user?.username || 'Пользователь'}
                </Button>
              </Menu.Target>
              <Menu.Dropdown>
                <Menu.Item leftSection={<IconSettings size={14} />}>
                  Настройки
                </Menu.Item>
                <Menu.Divider />
                <Menu.Item 
                  leftSection={<IconLogout size={14} />}
                  onClick={logout}
                  color="red"
                >
                  Выйти
                </Menu.Item>
              </Menu.Dropdown>
            </Menu>
          </Group>
        </Group>
      </AppShell.Header>

      <AppShell.Navbar p="md">
        <Stack gap="xs">
          {navigation.map((item) => (
            <NavLink
              key={item.href}
              href={item.href}
              label={item.label}
              leftSection={<item.icon size={16} />}
              active={location.pathname === item.href}
            />
          ))}
        </Stack>
      </AppShell.Navbar>

      <AppShell.Main>
        {children}
      </AppShell.Main>
    </AppShell>
  )
}
