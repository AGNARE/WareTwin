import { useCallback, useEffect, useState } from 'react'
import { API_BASE, type TwinState } from '../api'
import { apiFetch } from '../auth'
import { Scene } from '../scene/Scene'
import { KpiColumn, Legend, ShipmentCard, SidePanel, TopBar } from '../ui/Panels'
import { QueuePanel } from '../ui/Queue'

type DemoState = { site: string; started: boolean; paused: boolean }

function DemoBar({ site }: { site: string }) {
  const [demo, setDemo] = useState<DemoState | null>(null)
  const [busy, setBusy] = useState('')

  const load = useCallback(() => {
    apiFetch('/api/demo/state')
      .then((r) => r.json() as Promise<DemoState>)
      .then(setDemo)
      .catch(() => undefined)
  }, [])

  useEffect(() => {
    load()
    const timer = window.setInterval(load, 3000)
    return () => window.clearInterval(timer)
  }, [load])

  const action = async (kind: 'start' | 'pause' | 'reset') => {
    if (kind === 'reset' && !window.confirm(
      'Сбросить ВСЕ площадки к начальному состоянию демо? Текущая сцена и журнал будут очищены.')) {
      return
    }
    setBusy(kind)
    try {
      await fetch(`${API_BASE}/api/demo/${kind}`, { method: 'POST' })
      if (kind === 'reset') window.location.reload()
      else load()
    } finally {
      setBusy('')
    }
  }

  const paused = demo?.paused ?? false

  return (
    <div className="demo-bar panel">
      <span className={`demo-dot ${paused ? 'paused' : ''}`} />
      <span className="demo-label">{paused ? 'пауза' : 'демо идёт'}</span>
      <button type="button" className="btn btn-small btn-ghost"
        disabled={busy !== '' || !paused} onClick={() => action('start')}>
        Продолжить
      </button>
      <button type="button" className="btn btn-small btn-ghost"
        disabled={busy !== '' || paused} onClick={() => action('pause')}>
        Пауза
      </button>
      <button type="button" className="btn btn-small"
        disabled={busy !== ''} onClick={() => action('reset')}
        title="Сбрасывает все площадки, не только текущую">
        Сброс всех площадок
      </button>
      <span
        className="demo-note"
        title="Планировка площадки приблизительная, операционные данные синтетические. Учебный проект по открытым материалам."
      >
        учебная модель · {site}
      </span>
    </div>
  )
}

export function Overview({ states, active, onSelect, connected, state, role }: {
  states: Record<string, TwinState>
  active: string
  onSelect: (code: string) => void
  connected: boolean
  state: TwinState
  role: string
}) {
  const [cvInfo, setCvInfo] = useState<{ ready: boolean; label?: string; map50?: number | null } | null>(null)

  useEffect(() => {
    fetch(`${API_BASE}/api/cv/status`)
      .then((r) => r.json() as Promise<{ ready?: boolean; label?: string; map50?: number | null }>)
      .then((data) => setCvInfo({ ready: Boolean(data.ready), label: data.label, map50: data.map50 }))
      .catch(() => setCvInfo({ ready: false }))
  }, [])

  return (
    <div className="page-overview">
      <Scene state={state} />

      <TopBar
        states={states}
        active={active}
        onSelect={onSelect}
        connected={connected}
        clock={state.clock.time}
      />
      {role === 'admin' ? <DemoBar site={state.site.code} /> : null}
      <KpiColumn state={state} />
      <SidePanel state={state} cv={cvInfo} />
      <QueuePanel site={state.site.code} queue={state.queue} canAct={role !== 'viewer'} />
      <ShipmentCard state={state} />
      <Legend />
    </div>
  )
}
