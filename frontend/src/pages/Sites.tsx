import { useEffect, useState } from 'react'
import { API_BASE } from '../api'

type SiteSummary = {
  code: string
  name: string
  kind: string
  city: string
  clock: string
  kpi: {
    on_time_pct: number
    trucks_on_site: number
    docks_used: number
    docks_total: number
    stock_on_hand: number
    capacity_pct: number
    outbound_today: number
    avg_dwell_min: number
    cv_events_today: number
  }
  events: { time: string; message: string }[]
}

const KIND_RU: Record<string, string> = {
  distribution: 'распределительный центр',
  cold_chain: 'холодовая цепь',
  robotics: 'автоматизированный',
}

export function Sites({ onOpen }: { onOpen: (code: string) => void }) {
  const [sites, setSites] = useState<SiteSummary[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    let alive = true
    const load = () => {
      fetch(`${API_BASE}/api/overview`)
        .then((r) => r.json() as Promise<SiteSummary[]>)
        .then((data) => { if (alive) setSites(data) })
        .catch(() => { if (alive) setError('не удалось загрузить площадки') })
    }
    load()
    const timer = window.setInterval(load, 3000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [])

  const worst = sites.reduce<SiteSummary | null>((acc, s) =>
    !acc || s.kpi.on_time_pct < acc.kpi.on_time_pct ? s : acc, null)

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Площадки</h1>
          <p>Три склада в одной системе: сравните метрики и откройте нужный</p>
        </div>
        {worst ? (
          <div className="page-badge">
            требует внимания: <b>{worst.name}</b> · {worst.kpi.on_time_pct}% в срок
          </div>
        ) : null}
      </header>

      {error ? <div className="page-empty">{error}</div> : null}

      <div className="site-grid">
        {sites.map((site) => (
          <article key={site.code} className="panel site-card">
            <div className="site-card-head">
              <div>
                <code>{site.code}</code>
                <h2>{site.name}</h2>
                <p>{KIND_RU[site.kind] ?? site.kind} · {site.city}</p>
              </div>
              <span className={`pill ${site.kpi.on_time_pct < 90 ? 'warn' : ''}`}>
                {site.kpi.on_time_pct < 90 ? 'риск SLA' : 'Operational'}
              </span>
            </div>

            <div className="site-stats">
              <div>
                <span>в срок</span>
                <b>{site.kpi.on_time_pct}%</b>
              </div>
              <div>
                <span>машин</span>
                <b>{site.kpi.trucks_on_site}</b>
              </div>
              <div>
                <span>доки</span>
                <b>{site.kpi.docks_used}/{site.kpi.docks_total}</b>
              </div>
              <div>
                <span>цикл</span>
                <b>{site.kpi.avg_dwell_min} мин</b>
              </div>
            </div>

            <div className="site-bar">
              <div><span>заполнено {site.kpi.capacity_pct}%</span><span>{site.kpi.stock_on_hand} паллет</span></div>
              <div className="bar"><i style={{ width: `${Math.min(100, site.kpi.capacity_pct)}%` }} /></div>
            </div>

            <div className="site-events">
              {site.events.slice(0, 3).map((event, index) => (
                <div key={index} className="site-event">
                  <time>{event.time}</time>
                  <span>{event.message}</span>
                </div>
              ))}
            </div>

            <div className="site-foot">
              <span className="muted">камера: {site.kpi.cv_events_today} событий за сутки</span>
              <button type="button" className="btn" onClick={() => onOpen(site.code)}>
                Открыть на карте
              </button>
            </div>
          </article>
        ))}
      </div>
    </div>
  )
}
