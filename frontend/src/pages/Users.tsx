import { useEffect, useState } from 'react'
import { apiFetch, getUser, type User } from '../auth'

const ROLE_OPTIONS = [
  { id: 'admin', label: 'Администратор' },
  { id: 'dispatcher', label: 'Диспетчер' },
  { id: 'viewer', label: 'Наблюдатель' },
]

export function Users() {
  const me = getUser()
  const [users, setUsers] = useState<User[]>([])
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [form, setForm] = useState({ username: '', full_name: '', password: '', role: 'dispatcher' })
  const [busy, setBusy] = useState(false)

  const load = () => {
    apiFetch('/api/users')
      .then(async (r) => {
        if (!r.ok) throw new Error((await r.json()).detail ?? 'не удалось загрузить')
        return r.json() as Promise<User[]>
      })
      .then(setUsers)
      .catch((e) => setError(e.message))
  }

  useEffect(load, [])

  const create = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    setNotice('')
    try {
      const response = await apiFetch('/api/users', {
        method: 'POST',
        body: JSON.stringify(form),
      })
      const data = (await response.json()) as User & { detail?: string }
      if (!response.ok) throw new Error(data.detail ?? 'не удалось создать')
      setNotice(`Пользователь ${data.username} создан`)
      setForm({ username: '', full_name: '', password: '', role: 'dispatcher' })
      load()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'ошибка')
    } finally {
      setBusy(false)
    }
  }

  const patch = async (id: number, payload: Record<string, unknown>) => {
    setError('')
    const response = await apiFetch(`/api/users/${id}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    })
    if (!response.ok) {
      setError(((await response.json()) as { detail?: string }).detail ?? 'не удалось изменить')
      return
    }
    load()
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Пользователи</h1>
          <p>Доступ к платформе и права: администратор, диспетчер, наблюдатель</p>
        </div>
        <div className="page-badge">всего: <b>{users.length}</b></div>
      </header>

      <div className="panel table-card">
        <table className="grid-table">
          <thead>
            <tr>
              <th>Логин</th>
              <th>Имя</th>
              <th>Роль</th>
              <th>Статус</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {users.map((u) => (
              <tr key={u.id} className={u.active ? '' : 'row-risk'}>
                <td className="mono">{u.username}{u.username === me?.username ? ' (вы)' : ''}</td>
                <td>{u.full_name || '—'}</td>
                <td>
                  <select
                    value={u.role}
                    onChange={(e) => patch(u.id, { role: e.target.value })}
                    disabled={u.username === me?.username}
                  >
                    {ROLE_OPTIONS.map((r) => (
                      <option key={r.id} value={r.id}>{r.label}</option>
                    ))}
                  </select>
                </td>
                <td>
                  <span className={`chip ${u.active ? '' : 'warn'}`}>
                    {u.active ? 'активен' : 'заблокирован'}
                  </span>
                </td>
                <td>
                  <button
                    type="button"
                    className="btn btn-small btn-ghost"
                    disabled={u.username === me?.username}
                    onClick={() => patch(u.id, { active: !u.active })}
                  >
                    {u.active ? 'Заблокировать' : 'Разблокировать'}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {users.length === 0 ? <div className="page-empty">Загрузка…</div> : null}
      </div>

      <section className="panel card users-create">
        <div className="card-head">
          <div className="card-title">Новый пользователь</div>
          <span className="card-sub">пароль не короче 6 символов</span>
        </div>
        <form onSubmit={create} className="users-form">
          <input
            placeholder="логин"
            value={form.username}
            onChange={(e) => setForm({ ...form, username: e.target.value })}
            required
            minLength={3}
          />
          <input
            placeholder="имя и фамилия"
            value={form.full_name}
            onChange={(e) => setForm({ ...form, full_name: e.target.value })}
          />
          <input
            type="password"
            placeholder="пароль"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            required
            minLength={6}
          />
          <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
            {ROLE_OPTIONS.map((r) => (
              <option key={r.id} value={r.id}>{r.label}</option>
            ))}
          </select>
          <button type="submit" className="btn" disabled={busy}>
            {busy ? 'Создаём…' : 'Создать'}
          </button>
        </form>
        {error ? <div className="action-error">{error}</div> : null}
        {notice ? <div className="action-notice">{notice}</div> : null}
      </section>
    </div>
  )
}
