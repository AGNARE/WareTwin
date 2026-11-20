import { useState } from 'react'
import { login } from '../auth'

const DEMO = [
  { user: 'dispatcher', pass: 'Dispatch123!', role: 'Диспетчер', note: 'очередь, доки, приёмка', initial: 'Д' },
  { user: 'admin', pass: 'Admin123!', role: 'Администратор', note: 'пользователи и демо', initial: 'А' },
  { user: 'viewer', pass: 'View123!', role: 'Наблюдатель', note: 'только просмотр', initial: 'Н' },
]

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

  return (
    <div className="auth">
      <section className="auth-panel">
        <header className="auth-top">
          <a className="auth-brand" href="/">
            <span className="brand-mark">W</span>
            <span>WareTwin</span>
          </a>
          <a className="auth-help" href="/">На главную</a>
        </header>

        <div className="auth-body">
          <h1>Вход в систему</h1>
          <p className="auth-lead">
            Площадки, очередь на КПП и действия диспетчера — по вашей роли.
          </p>

          <form onSubmit={submit} className="auth-form">
            <label>
              <span>Логин</span>
              <input
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                autoComplete="username"
                required
              />
            </label>
            <label>
              <span>Пароль</span>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                autoComplete="current-password"
                required
              />
            </label>

            {error ? <div className="auth-error">{error}</div> : null}

            <button type="submit" className="auth-submit" disabled={busy}>
              {busy ? 'Проверяем…' : 'Войти'}
            </button>
          </form>

          <div className="auth-demo">
            <div className="auth-demo-title">Демо-доступ · выберите роль</div>
            <div className="auth-demo-grid">
              {DEMO.map((item) => (
                <button
                  key={item.user}
                  type="button"
                  className="auth-role"
                  onClick={() => { setUsername(item.user); setPassword(item.pass); setError('') }}
                >
                  <span className="auth-role-avatar">{item.initial}</span>
                  <span className="auth-role-text">
                    <b>{item.role}</b>
                    <i>{item.note}</i>
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>

        <footer className="auth-foot">
          Учебный стенд · данные синтетические · не для принятия решений
        </footer>
      </section>

      <aside className="auth-visual">
        <img src="/photos/racking.jpg" alt="Стеллажи склада: оранжевые балки, паллетное хранение" />
        <div className="auth-visual-shade" />
        <div className="auth-visual-content">
          <div className="auth-visual-kicker">Площадка SL-01 · Бишкек</div>
          <p className="auth-quote">
            «Раньше звонил на площадку, чтобы понять, что у третьего дока.
            Теперь смотрю и вижу сам».
          </p>
          <div className="auth-stats">
            <div><b>6</b><span>ворот на площадке</span></div>
            <div><b>2–3 мин</b><span>реакция вместо 15–40</span></div>
            <div><b>24/7</b><span>картина без обзвона</span></div>
          </div>
        </div>
        <div className="auth-visual-note">Фото: стеллажный склад, открытые материалы</div>
      </aside>
    </div>
  )
}
