import { useEffect, useMemo, useState } from 'react'
import { API_BASE, downloadCsv } from '../api'

type EventRow = {
  time: string
  type: string
  message: string
  severity: 'info' | 'ok' | 'warn'
}

const GROUPS: { id: string; label: string; prefixes: string[] }[] = [
  { id: 'all', label: 'Все', prefixes: [] },
  { id: 'ship', label: 'Отгрузка', prefixes: ['SHIPMENT_'] },
  { id: 'inbound', label: 'Приёмка', prefixes: ['INBOUND_'] },
  { id: 'yard', label: 'Двор и доки', prefixes: ['TRUCK_', 'DOCK_'] },
  { id: 'cv', label: 'Камеры', prefixes: ['CV_'] },
]

const TYPE_RU: Record<string, string> = {
  SHIPMENT_DELIVERED: 'доставка',
  SHIPMENT_CANCELLED: 'отмена',
  TRUCK_ARRIVED: 'машина на КПП',
  TRUCK_DEPARTED: 'машина выехала',
  TRUCK_LEFT: 'машина уехала',
  DOCK_ASSIGNED: 'назначен док',
  LOADING_STARTED: 'погрузка',
  PUTAWAY: 'приёмка паллет',
  INBOUND_ARRIVED: 'поставка прибыла',
  INBOUND_UNLOADING: 'разгрузка',
  INBOUND_DONE: 'поставка размещена',
  CV_DETECTION: 'детекция',
  CV_TRACK_ENTER: 'объект в зоне',
  CV_TRACK_EXIT: 'объект вышел',
  CV_LONG_DWELL: 'простой',
}

export function Events({ site, focus }: { site: string; focus?: string }) {
  const [rows, setRows] = useState<EventRow[]>([])
  const [group, setGroup] = useState('all')
  const [query, setQuery] = useState(focus ?? '')

  useEffect(() => {
    if (focus) setQuery(focus)
  }, [focus])

  useEffect(() => {
    let alive = true
    const load = () => {
      fetch(`${API_BASE}/api/events?site=${site}&limit=200`)
        .then((r) => r.json() as Promise<EventRow[]>)
        .then((data) => { if (alive) setRows(data) })
        .catch(() => undefined)
    }
    load()
    const timer = window.setInterval(load, 4000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [site])

  const filtered = useMemo(() => {
    const active = GROUPS.find((g) => g.id === group)
    const prefixes = active?.prefixes ?? []
    const needle = query.trim().toLowerCase()
    return rows.filter((row) => {
      const byGroup = prefixes.length === 0 || prefixes.some((p) => row.type.startsWith(p))
      const byText = !needle || row.message.toLowerCase().includes(needle)
      return byGroup && byText
    })
  }, [rows, group, query])

  const counts = useMemo(() => {
    const map: Record<string, number> = {}
    for (const row of rows) {
      for (const g of GROUPS) {
        if (g.id === 'all') continue
        if (g.prefixes.some((p) => row.type.startsWith(p))) {
          map[g.id] = (map[g.id] ?? 0) + 1
        }
      }
    }
    return map
  }, [rows])

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Журнал событий</h1>
          <p>Всё, что произошло на площадке: отгрузки, приёмка, двор, камеры</p>
        </div>
        <div className="page-badge">
          показано <b>{filtered.length}</b> из {rows.length}
        </div>
      </header>

      <div className="toolbar">
        <div className="chips">
          {GROUPS.map((item) => (
            <button
              key={item.id}
              type="button"
              className={`chip-btn ${group === item.id ? 'active' : ''}`}
              onClick={() => setGroup(item.id)}
            >
              {item.label}
              {item.id !== 'all' && counts[item.id] ? ` · ${counts[item.id]}` : ''}
            </button>
          ))}
        </div>
        <input
          className="search-input"
          placeholder="Поиск по тексту события…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <button type="button" className="btn btn-ghost" onClick={() => downloadCsv('events', site)}>
          Экспорт CSV
        </button>
      </div>

      <div className="panel table-card">
        <table className="grid-table">
          <thead>
            <tr>
              <th>Время</th>
              <th>Тип</th>
              <th>Событие</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((row, index) => (
              <tr key={`${row.time}-${index}`} className={row.severity === 'warn' ? 'row-risk' : ''}>
                <td className="num">{row.time}</td>
                <td className="muted">{TYPE_RU[row.type] ?? row.type}</td>
                <td>{row.message}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {filtered.length === 0 ? <div className="page-empty">Ничего не найдено</div> : null}
      </div>

      <p className="page-note">
        Журнал хранит последние 200 событий площадки. События камеры подтверждаются
        по трём кадрам, поэтому в журнал попадают только устойчивые детекции.
      </p>
    </div>
  )
}
