import { useEffect, useMemo, useState } from 'react'
import { API_BASE, downloadCsv } from '../api'

type Shipment = {
  code: string
  status: 'picked' | 'loaded' | 'in_transit' | 'delivered'
  counterparty: string
  pallets: number
  created: string | null
  loaded: string | null
  planned: string | null
  promised: string | null
  on_time: number | null
  risk: boolean
  truck: string | null
  truck_status: string | null
  dock: string | null
}

type Detail = {
  code: string
  status: string
  counterparty: string
  pallets_count: number
  created: string | null
  loaded: string | null
  planned: string | null
  promised: string | null
  on_time: number | null
  risk: boolean
  delay_min: number
  truck: { code: string; carrier: string; status: string; dock: string | null } | null
  pallets: { code: string; qty: number }[]
  events: { time: string; type: string; message: string; severity: string }[]
}

const STATUS: { id: string; label: string }[] = [
  { id: '', label: 'Все' },
  { id: 'picked', label: 'Собраны' },
  { id: 'in_transit', label: 'В пути' },
  { id: 'delivered', label: 'Доставлены' },
]

const STATUS_RU: Record<string, string> = {
  picked: 'собран',
  loaded: 'погружен',
  in_transit: 'в пути',
  delivered: 'доставлен',
}

const TRUCK_RU: Record<string, string> = {
  en_route: 'в пути',
  at_gate: 'на КПП',
  docking: 'стыковка',
  loading: 'погрузка',
  departed: 'выехал',
}

export function Shipments({ site, role, focus }: {
  site: string
  role: string
  focus?: string
}) {
  const canAct = role !== 'viewer'
  const [items, setItems] = useState<Shipment[]>([])
  const [status, setStatus] = useState('')
  const [onlyRisk, setOnlyRisk] = useState(false)
  const [query, setQuery] = useState(focus ?? '')
  const [refresh, setRefresh] = useState(0)
  const [busy, setBusy] = useState<string | null>(null)
  const [notice, setNotice] = useState('')
  const [selected, setSelected] = useState<string | null>(null)
  const [detail, setDetail] = useState<Detail | null>(null)
  const [detailError, setDetailError] = useState(false)

  useEffect(() => {
    if (focus) setQuery(focus)
  }, [focus])

  // прямые ссылки: /?open=SHP-82266#shipments открывает карточку сразу
  useEffect(() => {
    const value = new URLSearchParams(window.location.search).get('open')
    if (value) {
      const code = value.startsWith('#') ? value : `#${value}`
      setSelected(code)
    }
  }, [])

  useEffect(() => {
    let alive = true
    const load = () => {
      fetch(`${API_BASE}/api/shipments?site=${site}&limit=80`)
        .then((r) => r.json() as Promise<Shipment[]>)
        .then((data) => { if (alive) setItems(data) })
        .catch(() => undefined)
    }
    load()
    const timer = window.setInterval(load, 3000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [site, refresh])

  useEffect(() => {
    if (!selected) {
      setDetail(null)
      setDetailError(false)
      return
    }
    let alive = true
    const load = () => {
      fetch(`${API_BASE}/api/shipments/${encodeURIComponent(selected.replace('#', ''))}`)
        .then((r) => {
          if (!r.ok) throw new Error(`HTTP ${r.status}`)
          return r.json() as Promise<Detail>
        })
        .then((data) => {
          if (!alive) return
          setDetail(data)
          setDetailError(false)
        })
        .catch(() => {
          if (!alive) return
          setDetail(null)
          setDetailError(true)
        })
    }
    load()
    const timer = window.setInterval(load, 3000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [selected, refresh])

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') setSelected(null)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const rows = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return items.filter((item) =>
      (!status || item.status === status)
      && (!onlyRisk || item.risk)
      && (!needle || item.code.toLowerCase().includes(needle)
        || item.counterparty.toLowerCase().includes(needle)))
  }, [items, status, onlyRisk, query])

  const risky = items.filter((i) => i.risk && i.status !== 'delivered').length

  const reassign = async (truck: string) => {
    setBusy(truck)
    try {
      const response = await fetch(`${API_BASE}/api/actions/reassign-dock`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          site,
          truck,
          role,
          actor: role === 'viewer' ? 'Наблюдатель' : 'Диспетчер',
        }),
      })
      const data = (await response.json()) as { dock?: string; from?: string; detail?: string }
      if (!response.ok) {
        setNotice(data.detail ?? 'не удалось переставить машину')
      } else {
        setNotice(`${truck}: ${data.from} → ${data.dock}`)
        setRefresh((v) => v + 1)
      }
    } catch {
      setNotice('сервер недоступен')
    } finally {
      setBusy(null)
    }
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Отправки</h1>
          <p>Что едет, что уже доставлено и что рискует опоздать. Клик по строке — карточка</p>
        </div>
        <div className="page-badge">
          в риске: <b>{risky}</b> · всего {items.length}
        </div>
      </header>

      <div className="toolbar">
        <div className="chips">
          {STATUS.map((item) => (
            <button
              key={item.id || 'all'}
              type="button"
              className={`chip-btn ${status === item.id ? 'active' : ''}`}
              onClick={() => setStatus(item.id)}
            >
              {item.label}
            </button>
          ))}
        </div>
        <input
          className="search-input"
          placeholder="Поиск по отправке или получателю…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <label className="capture-toggle">
          <input type="checkbox" checked={onlyRisk} onChange={(e) => setOnlyRisk(e.target.checked)} />
          только с риском
        </label>
        <button type="button" className="btn btn-ghost" onClick={() => downloadCsv('shipments', site)}>
          Экспорт CSV
        </button>
        {notice ? <span className="action-notice">{notice}</span> : null}
      </div>

      <div className="panel table-card">
        <table className="grid-table">
          <thead>
            <tr>
              <th>Отправка</th>
              <th>Получатель</th>
              <th>Машина</th>
              <th>Док</th>
              <th>Паллет</th>
              <th>Обещано</th>
              <th>Прогноз</th>
              <th>Статус</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr
                key={row.code}
                className={`clickable ${row.risk && row.status !== 'delivered' ? 'row-risk' : ''} ${selected === row.code ? 'row-active' : ''}`}
                onClick={() => setSelected(row.code)}
              >
                <td className="mono">{row.code}</td>
                <td>{row.counterparty}</td>
                <td className="mono">{row.truck ?? '—'}</td>
                <td className="muted">{row.dock ?? '—'}</td>
                <td className="num">{row.pallets}</td>
                <td className="num">{row.promised ?? '—'}</td>
                <td className="num">{row.planned ?? '—'}</td>
                <td>
                  <span className={`chip ${row.status === 'delivered'
                    ? (row.on_time ? '' : 'warn')
                    : row.risk ? 'warn' : 'info'}`}>
                    {STATUS_RU[row.status] ?? row.status}
                    {row.status === 'delivered' && (row.on_time ? ' · в срок' : ' · с опозданием')}
                  </span>
                </td>
                <td onClick={(e) => e.stopPropagation()}>
                  {canAct && row.truck && (row.truck_status === 'docking' || row.truck_status === 'loading') ? (
                    <button
                      type="button"
                      className="btn btn-small"
                      disabled={busy === row.truck}
                      onClick={() => row.truck && reassign(row.truck)}
                    >
                      {busy === row.truck ? '…' : 'Сменить док'}
                    </button>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {rows.length === 0 ? <div className="page-empty">Нет отправок по фильтру</div> : null}
      </div>

      <p className="page-note">
        «Сменить док» переставляет машину на свободный док — в 3D-сцене это видно
        сразу, а в журнале появляется событие от имени диспетчера.
      </p>

      {selected ? (
        <div className="drawer-backdrop" onClick={() => setSelected(null)}>
          <aside className="drawer panel" onClick={(e) => e.stopPropagation()}>
            {detailError ? (
              <div className="page-empty">Отправка не найдена — возможно, её уже нет в системе</div>
            ) : !detail ? (
              <div className="page-empty">Загрузка карточки…</div>
            ) : (
              <>
                <header className="drawer-head">
                  <div>
                    <code>{detail.code}</code>
                    <h2>{detail.counterparty}</h2>
                    <span className={`chip ${detail.risk ? 'warn' : 'info'}`}>
                      {STATUS_RU[detail.status] ?? detail.status}
                      {detail.risk && detail.status !== 'delivered' ? ' · риск' : ''}
                    </span>
                  </div>
                  <button type="button" className="drawer-close" onClick={() => setSelected(null)}>
                    ✕
                  </button>
                </header>

                <div className="drawer-stats">
                  <div><span>паллет</span><b>{detail.pallets_count}</b></div>
                  <div><span>собран</span><b>{detail.created ?? '—'}</b></div>
                  <div><span>погружен</span><b>{detail.loaded ?? '—'}</b></div>
                  <div><span>обещано</span><b>{detail.promised ?? '—'}</b></div>
                  <div><span>прогноз</span><b>{detail.planned ?? '—'}</b></div>
                  <div><span>опоздание</span><b>{detail.delay_min ? `${detail.delay_min} мин` : '—'}</b></div>
                </div>

                <section className="drawer-block">
                  <h3>Машина</h3>
                  {detail.truck ? (
                    <div className="drawer-row">
                      <b>{detail.truck.code}</b>
                      <span>{detail.truck.carrier}</span>
                      <span className="muted">
                        {TRUCK_RU[detail.truck.status] ?? detail.truck.status}
                        {detail.truck.dock ? ` · ${detail.truck.dock}` : ''}
                      </span>
                      {canAct && (detail.truck.status === 'docking' || detail.truck.status === 'loading') ? (
                        <button
                          type="button"
                          className="btn btn-small"
                          disabled={busy === detail.truck.code}
                          onClick={() => detail.truck && reassign(detail.truck.code)}
                        >
                          Сменить док
                        </button>
                      ) : null}
                    </div>
                  ) : (
                    <div className="muted">машина уже уехала</div>
                  )}
                </section>

                {detail.pallets.length > 0 || detail.status === 'picked' ? (
                <section className="drawer-block">
                  <h3>Паллеты в машине</h3>
                  {detail.pallets.length === 0 ? (
                    <div className="muted">пока не загружены</div>
                  ) : (
                    <div className="drawer-pallets">
                      {detail.pallets.map((pallet) => (
                        <span key={pallet.code} className="pallet-chip">
                          {pallet.code} · {pallet.qty}
                        </span>
                      ))}
                    </div>
                  )}
                </section>
                ) : null}

                <section className="drawer-block">
                  <h3>История</h3>
                  <div className="drawer-events">
                    {detail.events.length === 0 ? (
                      <div className="muted">событий пока нет</div>
                    ) : (
                      detail.events.map((event, index) => (
                        <div key={index} className="drawer-event">
                          <time>{event.time}</time>
                          <span>{event.message}</span>
                        </div>
                      ))
                    )}
                  </div>
                </section>
              </>
            )}
          </aside>
        </div>
      ) : null}
    </div>
  )
}
