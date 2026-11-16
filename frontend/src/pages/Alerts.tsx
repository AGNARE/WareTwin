import { useEffect, useState } from 'react'
import { API_BASE } from '../api'

type Alert = {
  id: string
  kind: string
  severity: 'warn' | 'info'
  title: string
  detail: string
  page: string
  query: string
}

type Response = { items: Alert[]; counts: { warn: number; info: number } }

const PAGE_RU: Record<string, string> = {
  shipments: 'Отправки',
  inventory: 'Товары',
  inbound: 'Приёмка',
  sites: 'Площадки',
  cameras: 'Камеры',
}

export function Alerts({ site, onOpen }: {
  site: string
  onOpen: (page: string, query?: string) => void
}) {
  const [data, setData] = useState<Response | null>(null)

  useEffect(() => {
    let alive = true
    const load = () => {
      fetch(`${API_BASE}/api/alerts?site=${site}`)
        .then((r) => r.json() as Promise<Response>)
        .then((payload) => { if (alive) setData(payload) })
        .catch(() => undefined)
    }
    load()
    const timer = window.setInterval(load, 4000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [site])

  const items = data?.items ?? []
  const warnings = items.filter((i) => i.severity === 'warn')
  const infos = items.filter((i) => i.severity === 'info')

  const renderCard = (item: Alert) => (
    <article key={item.id} className={`panel alert-card ${item.severity}`}>
      <div className="alert-head">
        <span className={`alert-dot ${item.severity}`} />
        <div>
          <h3>{item.title}</h3>
          <p>{item.detail}</p>
        </div>
      </div>
      <div className="alert-foot">
        <span className="alert-kind">куда смотреть: {PAGE_RU[item.page] ?? item.page}</span>
        <button type="button" className="btn" onClick={() => onOpen(item.page, item.query)}>
          Перейти
        </button>
      </div>
    </article>
  )

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Оповещения</h1>
          <p>Что требует внимания прямо сейчас — по правилам, а не «на глаз»</p>
        </div>
        <div className="page-badge">
          критично: <b>{data?.counts.warn ?? 0}</b> · к сведению: {data?.counts.info ?? 0}
        </div>
      </header>

      {items.length === 0 ? (
        <div className="panel page-empty">
          Всё в порядке: ни одного правила не сработало. Проверьте другую площадку.
        </div>
      ) : null}

      {warnings.length > 0 ? (
        <section className="alert-group">
          <h2>Требуют действия</h2>
          <div className="alert-grid">{warnings.map(renderCard)}</div>
        </section>
      ) : null}

      {infos.length > 0 ? (
        <section className="alert-group">
          <h2>К сведению</h2>
          <div className="alert-grid">{infos.map(renderCard)}</div>
        </section>
      ) : null}

      <p className="page-note">
        Правила: срыв срока отправки, остаток ниже точки заказа, заполнение склада
        &gt; 85%, очередь машин при занятых доках, опоздание поставки, долгий простой
        по данным камеры и молчащая камера.
      </p>
    </div>
  )
}
