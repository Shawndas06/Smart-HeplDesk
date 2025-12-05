import { Container, Paper, Title, Text, Button, Center, TextInput, PasswordInput, Stack, Alert } from '@mantine/core'
import { useAuth } from '../hooks/useAuth'
import { useState } from 'react'
import { IconAlertCircle } from '@tabler/icons-react'

export function LoginPage() {
  const { loginWithPassword } = useAuth()
  // Автоматический редирект после успешного входа
  // используем imperative навигацию, чтобы не требовался manual refresh
  const goHome = () => { window.location.href = '/' }
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setLoading(true)
    setError('')
    
    try {
      const success = await loginWithPassword(username, password)
      if (!success) {
        setError('Неверные учетные данные')
      } else {
        goHome()
      }
    } catch (err) {
      setError('Ошибка входа в систему')
    } finally {
      setLoading(false)
    }
  }

  return (
    <Container size={420} my={40}>
      <Center>
        <Stack gap="md" w="100%">
          <Paper withBorder shadow="md" p={30} mt={30} radius="md">
            <Stack gap="md" align="center">
              <Title order={2} ta="center">
                🏢 Smart Helpdesk
              </Title>
              <Text c="dimmed" size="sm" ta="center" mt={-5}>
                Войдите в систему управления заявками
              </Text>
            </Stack>

            <form onSubmit={handleSubmit}>
              <Stack gap="md" mt="md">
                {error && (
                  <Alert icon={<IconAlertCircle size={16} />} color="red">
                    {error}
                  </Alert>
                )}
                
                <TextInput
                  label="Имя пользователя"
                  placeholder="Введите имя пользователя"
                  value={username}
                  onChange={(e) => setUsername(e.target.value)}
                  required
                />
                
                <PasswordInput
                  label="Пароль"
                  placeholder="Введите пароль"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  required
                />
                
                <Button 
                  fullWidth 
                  mt="md" 
                  type="submit"
                  loading={loading}
                >
                  Войти
                </Button>
              </Stack>
            </form>

            <Text c="dimmed" size="sm" ta="center" mt="md">
              Демо доступ: admin / admin
            </Text>
          </Paper>
        </Stack>
      </Center>
    </Container>
  )
}
