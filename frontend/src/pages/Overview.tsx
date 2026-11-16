import { useEffect, useState } from 'react'
import { API_BASE, type TwinState } from '../api'
import { Scene } from '../scene/Scene'
import { KpiColumn, Legend, ShipmentCard, SidePanel, TopBar } from '../ui/Panels'

export function Overview({ states, active, onSelect, connected, state }: {
  states: Record<string, TwinState>
  active: string
  onSelect: (code: string) => void
  connected: boolean
  state: TwinState
}) {
  const [cvReady, setCvReady] = useState<boolean | null>(null)

  useEffect(() => {
    fetch(`${API_BASE}/api/cv/status`)
      .then((r) => r.json() as Promise<{ ready?: boolean }>)
      .then((data) => setCvReady(Boolean(data.ready)))
      .catch(() => setCvReady(false))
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
      <KpiColumn state={state} />
      <SidePanel state={state} cvReady={cvReady} />
      <ShipmentCard state={state} />
      <Legend />
    </div>
  )
}
