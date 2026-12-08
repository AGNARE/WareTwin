import type { Shipment, TwinState } from '../api'

const Icon = ({ d }: { d: string }) => (
  <svg width="17" height="17" viewBox="0 0 24 24" fill="none"
    stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
    <path d={d} />
  </svg>
)

const ICONS = {
  truck: 'M2 7h11v9H2zM13 10h5l3 3v3h-8zM6 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4zM17 19a2 2 0 1 0 0-4 2 2 0 0 0 0 4z',
  clock: 'M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18zM12 7v5l3 2',
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  box: 'M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8',
}

export function TopBar({
  states, active, onSelect, connected, clock,
}: {
  states: Record<string, TwinState>
  active: string
  onSelect: (code: string) => void
  connected: boolean
  clock: string
}) {
  return (
    <header className="topbar panel">
      <div className="brand">
        <div className="brand-mark">W</div>
        <div>
          <div className="brand-name">Обзор склада</div>
          <div className="brand-sub">что происходит на площадке сейчас</div>
        </div>
      </div>

      <div className="search">
        <span>Поиск по площадкам, грузовикам, паллетам…</span>
        <kbd>/</kbd>
      </div>

      <div className="sites">
        {Object.values(states).map((s) => (
          <button
            key={s.site.code}
            className={`site-chip ${s.site.code === active ? 'active' : ''}`}
            onClick={() => onSelect(s.site.code)}
            type="button"
          >
            <code>{s.site.code}</code>
            <span>{s.site.name}</span>
          </button>
        ))}
      </div>

      <div className="live">
        <span className={`dot ${connected ? '' : 'off'}`} />
        <b>{clock}</b>
        <span>{connected ? 'Live' : 'offline'}</span>
      </div>
      <div className="avatar">OPS</div>
    </header>
  )
}

export function KpiColumn({ state }: { state: TwinState }) {
  const { kpi } = state
  const inbound = state.trucks.filter((t) => t.status === 'en_route').length

  const cards = [
    {
      icon: ICONS.truck,
      label: 'Грузовиков на площадке',
      value: String(kpi.trucks_on_site),
      delta: inbound ? `+${inbound} в пути` : 'нет в пути',
      warn: false,
    },
    {
      icon: ICONS.clock,
      label: 'Доставка в срок',
      value: kpi.on_time_pct == null ? 'нет данных' : `${kpi.on_time_pct.toFixed(1)}%`,
      delta: kpi.on_time_sample
        ? `по последним ${kpi.on_time_sample} доставкам`
        : 'нет завершённых доставок',
      warn: kpi.on_time_pct != null && kpi.on_time_pct < 90,
    },
    {
      icon: ICONS.grid,
      label: 'Доки заняты',
      value: `${kpi.docks_used} / ${kpi.docks_total}`,
      delta: kpi.docks_used === kpi.docks_total ? 'все заняты' : 'есть свободные',
      warn: false,
    },
    {
      icon: ICONS.box,
      label: 'Запас на складе',
      value: kpi.stock_on_hand.toLocaleString('ru-RU'),
      delta: `${kpi.capacity_pct}% ёмкости`,
      warn: kpi.capacity_pct > 90,
    },
  ]

  return (
    <div className="kpis">
      {cards.map((c) => (
        <div key={c.label} className="kpi panel">
          <div className="kpi-icon"><Icon d={c.icon} /></div>
          <div>
            <div className="kpi-label">{c.label}</div>
            <div className="kpi-value">{c.value}</div>
            <div className={`kpi-delta ${c.warn ? 'warn' : ''}`}>{c.delta}</div>
          </div>
        </div>
      ))}
    </div>
  )
}

export function SidePanel({ state, cv }: {
  state: TwinState
  cv: { ready: boolean; label?: string; map50?: number | null } | null
}) {
  const { site, kpi, inventory, docks, events, trucks } = state

  return (
    <aside className="side">
      <div className="side-scroll">
        <section className="panel card site-card">
          {site.code === 'SL-01' ? (
            <img className="site-photo" src="/photos/facade.jpg" alt="Фасад площадки SL-01" loading="lazy" />
          ) : null}
          <div className="card-head">
            <div>
              <div className="card-title">{site.name}</div>
              <div className="card-sub">{site.address} · {site.city}</div>
            </div>
            <span className="pill">Operational</span>
          </div>

          <div className="stats">
            <div>
              <div className="stat-label">Запас на складе</div>
              <div className="stat-value">
                {kpi.stock_on_hand.toLocaleString('ru-RU')} <small>/ {site.capacity.toLocaleString('ru-RU')}</small>
              </div>
              <div className="bar"><i style={{ width: `${Math.min(100, kpi.capacity_pct)}%` }} /></div>
            </div>
            <div>
              <div className="stat-label">Отгружено сегодня</div>
              <div className="stat-value">{kpi.outbound_today} <small>машин</small></div>
            </div>
            <div>
              <div className="stat-label">Приёмка (put-away)</div>
              <div className="stat-value">{kpi.putaways_today} <small>паллет</small></div>
            </div>
            <div>
              <div className="stat-label">Цикл погрузки</div>
              <div className="stat-value">
                {kpi.avg_dwell_min == null
                  ? <span className="kpi-none">нет данных</span>
                  : <>{kpi.avg_dwell_min} <small>мин</small></>}
              </div>
            </div>
          </div>
        </section>

        <CvCard state={state} cv={cv} />

        <section className="panel card">
          <div className="card-head">
            <div className="card-title">Инвентарь</div>
            <span className="card-sub">{inventory.length} SKU</span>
          </div>
          <div className="rows">
            {inventory.slice(0, 6).map((item) => (
              <div key={item.code} className="row">
                <span className="name">{item.name}</span>
                <span className="num">{item.qty}</span>
                <span className={`chip ${item.status === 'Low stock' ? 'warn' : ''}`}>
                  {item.status === 'Low stock' ? 'мало' : 'в наличии'}
                </span>
              </div>
            ))}
          </div>
        </section>

        <section className="panel card">
          <div className="card-head">
            <div className="card-title">Доки</div>
            <span className="card-sub">{docks.filter((d) => d.status !== 'free').length} из {docks.length} занято</span>
          </div>
          <table className="docks">
            <tbody>
              {docks.map((d) => {
                const truck = trucks.find((t) => t.code === d.truck)
                return (
                  <tr key={d.code}>
                    <td>{d.code}</td>
                    <td className="muted">{truck ? `${truck.code} · ${truck.carrier}` : 'свободен'}</td>
                    <td className="right">
                      <span className={`chip ${d.status === 'free' ? '' : 'warn'}`}>
                        {d.status === 'free' ? 'свободен' : d.status === 'docking' ? 'стыковка' : 'погрузка'}
                      </span>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </section>

        <section className="panel card">
          <div className="card-head">
            <div className="card-title">Лента событий</div>
            <span className="card-sub">live</span>
          </div>
          <div className="feed">
            {events.slice(0, 6).map((e, i) => (
              <div key={`${e.time}-${i}`} className="feed-item">
                <time>{e.time}</time>
                <span>{e.message}</span>
              </div>
            ))}
          </div>
        </section>
      </div>
    </aside>
  )
}

export function CvCard({ state, cv }: {
  state: TwinState
  cv: { ready: boolean; label?: string; map50?: number | null } | null
}) {
  const ready = cv ? cv.ready : null
  const cvEvents = state.events.filter((e) => e.type === 'CV_DETECTION')
  const last = cvEvents[0]

  return (
    <section className="panel card">
      <div className="card-head">
        <div className="card-title">Машинное зрение</div>
        <span className={`pill ${ready ? '' : 'warn'}`}>
          {ready == null ? 'проверка…' : ready ? 'модель загружена' : 'нет весов'}
        </span>
      </div>
      <div className="card-sub" style={{ marginTop: 6 }}>
        {cv?.label
          ? `${cv.label} · mAP@0.5 ${cv.map50 ?? '—'}`
          : 'YOLO11n · кадры генерируются из этой же сцены'}
      </div>
      <div className="rows">
        <div className="row">
          <span className="name">событий с камеры за сутки</span>
          <span className="num">{state.kpi.cv_events_today}</span>
        </div>
        <div className="row">
          <span className="name">последнее</span>
          <span className="num">{last ? last.message.replace('CV: ', '') : '—'}</span>
        </div>
      </div>
    </section>
  )
}

const STEPS: { key: Shipment['status']; label: string }[] = [
  { key: 'picked', label: 'Собран' },
  { key: 'loaded', label: 'Погружен' },
  { key: 'in_transit', label: 'В пути' },
  { key: 'delivered', label: 'Доставлен' },
]

export function ShipmentCard({ state }: { state: TwinState }) {
  const shipment =
    state.shipments.find((s) => s.status === 'in_transit')
    ?? state.shipments.find((s) => s.status !== 'delivered')
    ?? state.shipments[0]

  if (!shipment) return null

  const currentIndex = STEPS.findIndex((s) => s.key === shipment.status)
  const truck = state.trucks.find((t) => t.status !== 'en_route')

  const timeFor = (key: Shipment['status']): string => {
    const idx = STEPS.findIndex((s) => s.key === key)
    if (idx < currentIndex) return '✓'
    if (idx > currentIndex) return '—'
    if (key === 'picked') return shipment.created
    if (key === 'loaded') return '✓'
    if (key === 'in_transit') return shipment.planned ?? '—'
    return shipment.promised ?? '—'
  }

  return (
    <section className="shipment panel">
      <div className="ship-head">
        <div className="ship-code">{shipment.code}</div>
        <div className="ship-meta">
          → {shipment.counterparty} · {shipment.pallets} паллет
          {truck ? ` · ${truck.code}` : ''}
        </div>
        <span className="pill info" style={{ marginLeft: 'auto' }}>
          {STEPS[currentIndex]?.label ?? 'в работе'}
        </span>
      </div>

      <div className="timeline">
        {STEPS.map((step, i) => (
          <div key={step.key} className="step" style={{ flex: i === STEPS.length - 1 ? '0 0 auto' : 1 }}>
            <div className={`step-dot ${i < currentIndex ? 'step-done' : ''} ${i === currentIndex ? 'step-now' : ''}`}>
              {i < currentIndex ? '✓' : i + 1}
            </div>
            <div className="step-text">
              <span className="step-label">{step.label}</span>
              <span className="step-time">{timeFor(step.key)}</span>
            </div>
            {i < STEPS.length - 1 && <div className={`step-line ${i < currentIndex ? 'done' : ''}`} />}
          </div>
        ))}
      </div>
    </section>
  )
}

export function Legend() {
  return (
    <div className="legend panel">
      <span><i style={{ background: '#22c55e' }} />док свободен</span>
      <span><i style={{ background: '#f59e0b' }} />стыковка</span>
      <span><i style={{ background: '#3b82f6' }} />погрузка</span>
      <span><i style={{ background: '#f4b41a' }} />погрузчик</span>
    </div>
  )
}
