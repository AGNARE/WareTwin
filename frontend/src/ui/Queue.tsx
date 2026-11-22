import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { API_BASE, type QueueItem } from '../api'
import { apiFetch } from '../auth'

type DockOption = {
  code: string
  kind: string
  status: string
  available: boolean
  reason: string
  group: 'free_suitable' | 'busy_suitable' | 'unsuitable'
}

const GROUPS = [
  { id: 'free_suitable', title: 'Подходят и свободны', tone: 'ok' },
  { id: 'busy_suitable', title: 'Подходят, но заняты', tone: 'busy' },
  { id: 'unsuitable', title: 'Не подходят', tone: 'no' },
] as const

const CARGO_RU: Record<string, string> = { dry: 'обычный', cold: 'холодовой' }
const KIND_RU: Record<string, string> = { general: 'универсальный', cold: 'холодовой' }

export function QueuePanel({ site, queue, canAct = true }: {
  site: string
  queue: QueueItem[]
  canAct?: boolean
}) {
  const [selected, setSelected] = useState<QueueItem | null>(null)

  // прямая ссылка для показа: /?dock=TRK-950#overview открывает карточку машины
  useEffect(() => {
    const code = new URLSearchParams(window.location.search).get('dock')
    if (!code || selected) return
    const found = queue.find((item) => item.code === code)
    if (found) setSelected(found)
  }, [queue, selected])

  return (
    <div className="panel queue-card">
      <div className="card-head">
        <div className="card-title">Очередь на КПП</div>
        <span className="card-sub">{queue.length ? `${queue.length} машин` : 'пусто'}</span>
      </div>

      {queue.length === 0 ? (
        <div className="queue-empty">Машин нет — доки принимают по графику</div>
      ) : (
        <div className="queue-list">
          {queue.map((truck) => (
            <button
              key={truck.code}
              type="button"
              className="queue-row"
              onClick={() => setSelected(truck)}
            >
              <div>
                <b>{truck.code}</b>
                <span className="muted"> · {truck.carrier}</span>
                <div className="queue-meta">
                  <span className={`cargo cargo-${truck.cargo}`}>{CARGO_RU[truck.cargo] ?? truck.cargo}</span>
                  <span>{truck.shipment ?? 'без рейса'}</span>
                </div>
              </div>
              <div className="queue-wait">
                <b>{Math.round(truck.waiting_min)}</b>
                <span>мин</span>
              </div>
            </button>
          ))}
        </div>
      )}

      {selected ? (
        <DockPicker
          site={site}
          truck={selected}
          canAct={canAct}
          onClose={() => setSelected(null)}
        />
      ) : null}
    </div>
  )
}

function DockPicker({ site, truck, canAct, onClose }: {
  site: string
  truck: QueueItem
  canAct: boolean
  onClose: () => void
}) {
  const [options, setOptions] = useState<DockOption[]>([])
  const [choice, setChoice] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [done, setDone] = useState('')
  const [policy, setPolicy] = useState<boolean | null>(null)

  useEffect(() => {
    let alive = true
    const load = () => {
      apiFetch(`/api/actions/dock-options?site=${site}&truck=${truck.code}`)
        .then((r) => (r.ok ? r.json() : { docks: [], policy: undefined }) as Promise<{ docks: DockOption[]; policy?: { cold_accepts_dry: boolean } }>)
        .then((data) => {
          if (!alive) return
          const list = data.docks ?? []
          setOptions(list)
          setPolicy(data.policy?.cold_accepts_dry ?? null)
          setChoice((prev) => {
            if (prev && list.some((d) => d.code === prev && d.available)) return prev
            const first = list.find((d) => d.available)
            return first ? first.code : ''
          })
        })
        .catch(() => undefined)
    }
    load()
    const timer = window.setInterval(load, 3000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [site, truck.code])

  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  const assign = async () => {
    if (!choice || !canAct) return
    setBusy(true)
    setError('')
    try {
      const response = await apiFetch('/api/actions/assign-dock', {
        method: 'POST',
        body: JSON.stringify({ site, truck: truck.code, dock: choice, actor: 'Диспетчер' }),
      })
      const data = (await response.json()) as { detail?: string; dock?: string }
      if (!response.ok) {
        setError(data.detail ?? 'не удалось назначить док')
      } else {
        setDone(`${truck.code} → ${data.dock}`)
        window.setTimeout(onClose, 1200)
      }
    } catch {
      setError('сервер недоступен')
    } finally {
      setBusy(false)
    }
  }

  return createPortal(
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer panel" onClick={(e) => e.stopPropagation()}>
        <header className="drawer-head">
          <div>
            <code>ожидает на КПП</code>
            <h2>{truck.code}</h2>
            <span className="muted">
              {truck.carrier} · груз: {CARGO_RU[truck.cargo] ?? truck.cargo} · ждёт{' '}
              {Math.round(truck.waiting_min)} мин
            </span>
          </div>
          <button type="button" className="drawer-close" onClick={onClose}>✕</button>
        </header>

        <section className="drawer-block">
          <h3>Рейс</h3>
          <div className="drawer-row">
            <b>{truck.shipment ?? '—'}</b>
            <span className="muted">прибыл в {truck.gate_arrived}</span>
          </div>
        </section>

        <section className="drawer-block">
          <h3>Доки площадки</h3>
          {GROUPS.map((group) => {
            const list = options.filter((dock) => dock.group === group.id)
            if (list.length === 0) return null
            return (
              <div key={group.id} className="dock-group">
                <div className={`dock-group-title ${group.tone}`}>
                  {group.title} · {list.length}
                </div>
                {list.map((dock) => (
                  <label
                    key={dock.code}
                    className={`dock-option ${dock.available ? 'ok' : 'blocked'} ${choice === dock.code ? 'chosen' : ''}`}
                  >
                    <input
                      type="radio"
                      name="dock"
                      disabled={!dock.available}
                      checked={choice === dock.code}
                      onChange={() => setChoice(dock.code)}
                    />
                    <span className="dock-name">{dock.code}</span>
                    <span className="dock-kind">{KIND_RU[dock.kind] ?? dock.kind}</span>
                    <span className="dock-reason">
                      {dock.group === 'free_suitable' ? 'свободен — можно назначить'
                        : dock.group === 'busy_suitable' ? dock.reason || 'занят'
                          : dock.reason}
                    </span>
                  </label>
                ))}
              </div>
            )
          })}
          <div className="policy-note">
            Правило площадки: {policy ? 'холодовой док принимает обычный груз' : 'холодовой док — только для холодового груза'}.
            Холодовой груз всегда требует холодового дока.
          </div>
        </section>

        {error ? <div className="action-error">{error}</div> : null}
        {done ? <div className="action-notice">{done}</div> : null}

        <div className="drawer-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Отмена</button>
          <button
            type="button"
            className="btn"
            disabled={!choice || busy || !canAct}
            title={canAct ? '' : 'роль «Наблюдатель» не может назначать доки'}
            onClick={assign}
          >
            {canAct ? (busy ? 'Назначаем…' : `Назначить ${choice || 'док'}`) : 'Только просмотр'}
          </button>
        </div>
      </aside>
    </div>,
    document.body,
  )
}
