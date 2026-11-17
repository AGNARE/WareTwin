import { useState } from 'react'
import { login } from '../auth'

export function Login() {
  const [username, setUsername] = useState('dispatcher')
  const [password, setPassword] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const submit = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      await login(username.trim(), password)
      window.location.href = '/app'
    } catch (e) {
      setError(e instanceof Error ? e.message : 'не удалось войти')
    } finally {
      setBusy(false)
    }
  }

  const fill = (name: string, pass: string) => {
    setUsername(name)
    setPassword(pass)
    setError('')
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <a className="auth-brand" href="/">
          <span className="brand-mark">W</span>
          <span>WareTwin</span>
        </a>

        <h1>Вход в систему</h1>
        <p className="auth-sub">Доступ к площадкам, доклад и действиям — по роли.</p>

        <form onSubmit={submit} className="auth-form">
          <label>
            Логин
            <input
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              autoComplete="username"
              required
            />
          </label>
          <label>
            Пароль
            <input
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password"
              required
            />
          </label>

          {error ? <div className="auth-error">{error}</div> : null}

          <button type="submit" className="btn auth-submit" disabled={busy}>
            {busy ? 'Проверяем…' : 'Войти'}
          </button>
        </form>

        <div className="auth-demo">
          <div className="auth-demo-title">Демонстрационные учётные записи</div>
          <button type="button" className="auth-demo-row" onClick={() => fill('admin', 'Admin123!')}>
            <b>admin</b><span>Администратор · управление и действия</span>
          </button>
          <button type="button" className="auth-demo-row" onClick={() => fill('dispatcher', 'Dispatch123!')}>
            <b>dispatcher</b><span>Диспетчер · очередь и доки</span>
          </button>
          <button type="button" className="auth-demo-row" onClick={() => fill('viewer', 'View123!')}>
            <b>viewer</b><span>Наблюдатель · только просмотр</span>
          </button>
        </div>

        <a className="auth-back" href="/">← На главную</a>
      </div>

      <aside className="auth-aside">
        <div className="auth-aside-title">Что даёт вход</div>
        <ul>
          <li><b>Диспетчер</b> — видит очередь, назначает доки, подтверждает приёмку.</li>
          <li><b>Администратор</b> — управляет пользователями и демонстрацией.</li>
          <li><b>Наблюдатель</b> — смотрит площадку без права менять.</li>
        </ul>
        <p className="auth-note">
          Учебный стенд: данные синтетические, решения по ним не принимаются.
        </p>
      </aside>
    </div>
  )
}
