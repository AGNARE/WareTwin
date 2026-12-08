import { useEffect, useMemo, useRef, useState } from 'react'
import { API_BASE, type TwinState } from './api'
import { getUser, logout, type User } from './auth'
import { CaptureApp } from './capture/CaptureApp'
import { Alerts } from './pages/Alerts'
import { Analytics } from './pages/Analytics'
import { Events } from './pages/Events'
import { InboundPage } from './pages/Inbound'
import { Inventory } from './pages/Inventory'
import { Landing } from './pages/Landing'
import { Login } from './pages/Login'
import { ML } from './pages/ML'
import { Overview } from './pages/Overview'
import { Shipments } from './pages/Shipments'
import { Sites } from './pages/Sites'
import { Users } from './pages/Users'
import { useTwin } from './useTwin'

type PageId = 'overview' | 'alerts' | 'sites' | 'shipments' | 'inbound' | 'inventory'
  | 'analytics' | 'events' | 'users' | 'ml' | 'cameras'

const NAV: { id: PageId; label: string; hint: string; icon: string; adminOnly?: boolean }[] = [
  { id: 'overview', label: 'Обзор', hint: 'что происходит сейчас', icon: 'M3 12l9-9 9 9M5 10v10h14V10' },
  { id: 'alerts', label: 'Оповещения', hint: 'что требует внимания', icon: 'M12 3a6 6 0 00-6 6v4l-2 3h16l-2-3V9a6 6 0 00-6-6zM10 19a2 2 0 004 0' },
  { id: 'sites', label: 'Площадки', hint: 'сравнение складов', icon: 'M3 21h18M5 21V7l7-4 7 4v14M9 21v-6h6v6' },
  { id: 'shipments', label: 'Отправки', hint: 'заказы и сроки', icon: 'M3 7h13l4 4v6H3zM3 11h13M7 21a2 2 0 100-4 2 2 0 000 4M17 21a2 2 0 100-4 2 2 0 000 4' },
  { id: 'inbound', label: 'Приёмка', hint: 'поступления и разгрузка', icon: 'M12 3v12M8 11l4 4 4-4M4 21h16' },
  { id: 'inventory', label: 'Товары', hint: 'остатки и дефицит', icon: 'M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8' },
  { id: 'analytics', label: 'Аналитика', hint: 'динамика KPI', icon: 'M4 19V5M4 19h16M8 15l4-4 3 3 5-6' },
  { id: 'events', label: 'Журнал', hint: 'разбор инцидентов', icon: 'M4 5h16M4 12h16M4 19h10' },
  { id: 'cameras', label: 'Камеры', hint: 'машинное зрение', icon: 'M23 7l-7 5 7 5V7zM14 5H3v14h11z' },
  { id: 'ml', label: 'ML', hint: 'датасеты и обучение', icon: 'M12 3l8 4.5v9L12 21l-8-4.5v-9zM12 12l8-4.5M12 12v9M12 12L4 7.5', adminOnly: true },
  { id: 'users', label: 'Пользователи', hint: 'доступ и роли', icon: 'M16 21v-2a4 4 0 00-4-4H6a4 4 0 00-4 4v2M9 11a4 4 0 100-8 4 4 0 000 8M22 21v-2a4 4 0 00-3-3.87M16 3.13a4 4 0 010 7.75', adminOnly: true },
]

type SearchResult = {
  kind: string
  title: string
  subtitle: string
  page: PageId
  query: string
}

function readPage(): PageId {
  const hash = window.location.hash.replace('#', '').split('?')[0]
  return (NAV.find((n) => n.id === hash)?.id ?? 'overview') as PageId
}

function Icon({ d }: { d: string }) {
  return (
    <svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round">
      <path d={d} />
    </svg>
  )
}

function SearchBox({ onOpen, site }: {
  onOpen: (page: PageId, query?: string) => void
  site: string
}) {
  const [value, setValue] = useState('')
  const [results, setResults] = useState<SearchResult[]>([])
  const [open, setOpen] = useState(false)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => {
    window.clearTimeout(timer.current)
    if (value.trim().length < 2) {
      setResults([])
      return
    }
    timer.current = window.setTimeout(() => {
      fetch(`${API_BASE}/api/search?q=${encodeURIComponent(value.trim())}&site=${encodeURIComponent(site)}`)
        .then((r) => r.json() as Promise<{ results: SearchResult[] }>)
        .then((data) => { setResults(data.results ?? []); setOpen(true) })
        .catch(() => undefined)
    }, 250)
    return () => window.clearTimeout(timer.current)
  }, [value, site])

  return (
    <div className="nav-search">
      <input
        value={value}
        placeholder="Поиск: отправка, машина, SKU…"
        onChange={(e) => setValue(e.target.value)}
        onFocus={() => results.length > 0 && setOpen(true)}
        onBlur={() => window.setTimeout(() => setOpen(false), 150)}
      />
      {open && results.length > 0 ? (
        <div className="search-pop">
          {results.map((item, index) => (
            <button
              key={`${item.kind}-${index}`}
              type="button"
              onMouseDown={() => {
                onOpen(item.page, item.query)
                setOpen(false)
                setValue('')
              }}
            >
              <b>{item.title}</b>
              <i>{item.kind} · {item.subtitle}</i>
            </button>
          ))}
        </div>
      ) : null}
    </div>
  )
}

function Workspace({ user }: { user: User }) {
  const [page, setPage] = useState<PageId>(readPage)
  const [active, setActive] = useState('SL-01')
  const [focus, setFocus] = useState<{ page: PageId; query: string; nonce: number } | null>(null)
  const { states, connected } = useTwin()

  useEffect(() => {
    const onHash = () => setPage(readPage())
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])

  const codes = Object.keys(states)
  const state: TwinState | undefined = states[active] ?? (codes.length ? states[codes[0]] : undefined)

  const go = (id: PageId, query?: string) => {
    if (id === 'cameras') {
      window.open('/?capture=1&fixed=1', '_blank')
      return
    }
    if ((id === 'users' || id === 'ml') && user.role !== 'admin') return
    window.location.hash = id
    setPage(id)
    if (query) setFocus({ page: id, query, nonce: Date.now() })
  }

  const items = NAV.filter((item) => !item.adminOnly || user.role === 'admin')

  return (
    <div className="shell">
      <aside className="nav">
        <div className="nav-brand">
          <div className="brand-mark">W</div>
          <div>
            <div className="brand-name">WareTwin</div>
            <div className="brand-sub">склад как на ладони</div>
          </div>
        </div>

        <div className="nav-site">
          <label>Площадка</label>
          <select value={active} onChange={(e) => setActive(e.target.value)}>
            {codes.map((code) => (
              <option key={code} value={code}>
                {code} · {states[code]?.site.name ?? ''}
              </option>
            ))}
          </select>
        </div>

        <SearchBox onOpen={go} site={active} />

        <nav className="nav-items">
          {items.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`nav-item ${page === item.id ? 'active' : ''}`}
              onClick={() => go(item.id)}
            >
              <Icon d={item.icon} />
              <span>
                <b>{item.label}</b>
                <i>{item.hint}</i>
              </span>
            </button>
          ))}
        </nav>

        <div className="nav-user">
          <div className="nav-user-avatar">{user.full_name ? user.full_name[0] : user.username[0]}</div>
          <div className="nav-user-meta">
            <b>{user.full_name || user.username}</b>
            <span>{user.role_title}</span>
          </div>
          <button type="button" className="nav-logout" onClick={logout} title="Выйти">
            ⏻
          </button>
        </div>

        <div className="nav-foot">
          <span className={`dot ${connected ? '' : 'off'}`} />
          <span>{connected ? 'live' : 'offline'}</span>
          {state ? <span className="nav-clock">{state.clock.time}</span> : null}
        </div>
      </aside>

      <main className="content">
        {!state ? <div className="loading-screen">Подключение к цифровому двойнику…</div> : null}

        {state && page === 'overview' ? (
          <Overview
            states={states}
            active={active}
            onSelect={setActive}
            connected={connected}
            state={state}
            role={user.role}
          />
        ) : null}
        {page === 'sites' ? <Sites onOpen={(code) => { setActive(code); go('overview') }} /> : null}
        {state && page === 'shipments' ? (
          <Shipments site={state.site.code} role={user.role}
            focus={focus?.page === 'shipments' ? focus.query : undefined} />
        ) : null}
        {state && page === 'inbound' ? <InboundPage site={state.site.code} role={user.role} /> : null}
        {state && page === 'inventory' ? (
          <Inventory site={state.site.code} focus={focus?.page === 'inventory' ? focus.query : undefined} />
        ) : null}
        {state && page === 'analytics' ? <Analytics site={state.site.code} /> : null}
        {state && page === 'alerts' ? (
          <Alerts site={state.site.code} onOpen={(target, query) => go(target as PageId, query)} />
        ) : null}
        {state && page === 'events' ? (
          <Events site={state.site.code} focus={focus?.page === 'events' ? focus.query : undefined} />
        ) : null}
        {page === 'ml' && user.role === 'admin' ? <ML /> : null}
        {page === 'users' && user.role === 'admin' ? <Users /> : null}
      </main>
    </div>
  )
}

export default function App() {
  const capture = useMemo(
    () => new URLSearchParams(window.location.search).has('capture'), [])

  if (capture) return <CaptureApp />

  const path = window.location.pathname.replace(/\/+$/, '') || '/'
  if (path === '/login') return <Login />
  if (path !== '/app') return <Landing />

  const user = getUser()
  if (!user) {
    window.location.replace('/login')
    return null
  }

  return <Workspace user={user} />
}
