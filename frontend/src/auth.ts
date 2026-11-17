/** Сессия: токен, пользователь, защищённые запросы. */

const TOKEN_KEY = 'waretwin-token'
const USER_KEY = 'waretwin-user'

export type User = {
  id: number
  username: string
  full_name: string
  role: 'admin' | 'dispatcher' | 'viewer'
  role_title: string
  active: boolean
}

export const API = import.meta.env.VITE_API ?? 'http://127.0.0.1:8077'

export function getToken(): string | null {
  return window.localStorage.getItem(TOKEN_KEY)
}

export function getUser(): User | null {
  const raw = window.localStorage.getItem(USER_KEY)
  if (!raw) return null
  try {
    return JSON.parse(raw) as User
  } catch {
    return null
  }
}

function saveSession(token: string, user: User): void {
  window.localStorage.setItem(TOKEN_KEY, token)
  window.localStorage.setItem(USER_KEY, JSON.stringify(user))
}

export function logout(): void {
  window.localStorage.removeItem(TOKEN_KEY)
  window.localStorage.removeItem(USER_KEY)
  window.location.href = '/login'
}

export function goApp(): void {
  window.location.href = '/app'
}

/** Запрос с токеном. На 401 — выход на страницу входа. */
export async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const token = getToken()
  const headers = new Headers(init.headers)
  if (!headers.has('Content-Type') && init.body) headers.set('Content-Type', 'application/json')
  if (token) headers.set('Authorization', `Bearer ${token}`)

  const response = await fetch(`${API}${path}`, { ...init, headers })
  if (response.status === 401) {
    window.localStorage.removeItem(TOKEN_KEY)
    window.localStorage.removeItem(USER_KEY)
    if (!window.location.pathname.startsWith('/login')) window.location.href = '/login'
  }
  return response
}

export async function login(username: string, password: string): Promise<User> {
  const response = await fetch(`${API}/api/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
  const data = (await response.json()) as { token?: string; user?: User; detail?: string }
  if (!response.ok || !data.token || !data.user) {
    throw new Error(data.detail ?? 'не удалось войти')
  }
  saveSession(data.token, data.user)
  return data.user
}

export const isAdmin = (user: User | null): boolean => user?.role === 'admin'
export const canAct = (user: User | null): boolean =>
  user?.role === 'admin' || user?.role === 'dispatcher'
