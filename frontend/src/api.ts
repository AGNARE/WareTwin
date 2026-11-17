/** Клиент к API и WebSocket цифрового двойника. */

export const API_BASE = import.meta.env.VITE_API ?? 'http://127.0.0.1:8077'
export const WS_URL =
  (import.meta.env.VITE_WS as string | undefined) ?? API_BASE.replace(/^http/, 'ws') + '/ws'

export type TruckStatus = 'en_route' | 'at_gate' | 'docking' | 'loading' | 'departed'
export type DockStatus = 'free' | 'docking' | 'loading'

export interface Truck {
  code: string
  carrier: string
  status: TruckStatus
  x: number
  z: number
  heading: number
  dock: string | null
}

export interface Dock {
  code: string
  x: number
  z: number
  status: DockStatus
  kind: string
  truck: string | null
}

export interface Forklift {
  code: string
  status: string
  x: number
  z: number
  heading: number
  battery: number
}

export interface Pallet {
  code: string
  x: number
  z: number
  sku: string
}

export interface InventoryItem {
  code: string
  name: string
  qty: number
  status: 'In stock' | 'Low stock'
}

export interface Shipment {
  code: string
  status: 'picked' | 'loaded' | 'in_transit' | 'delivered'
  counterparty: string
  pallets: number
  promised: string | null
  planned: string | null
  on_time: number | null
  created: string
}

export interface TwinEvent {
  time: string
  type: string
  message: string
  severity: 'info' | 'ok' | 'warn'
}

export interface QueueItem {
  code: string
  carrier: string
  cargo: string
  gate_arrived: string
  waiting_min: number
  shipment: string | null
}

export interface Kpi {
  on_time_pct: number | null
  on_time_sample: number
  dwell_sample: number
  trucks_on_site: number
  trucks_total: number
  docks_used: number
  docks_total: number
  stock_on_hand: number
  capacity_pct: number
  outbound_today: number
  putaways_today: number
  cv_events_today: number
  avg_dwell_min: number | null
}

export interface Layout {
  warehouse: { x: [number, number]; z: [number, number]; height: number }
  docks: { code: string; x: number; z: number }[]
  road: { z: number }
  gate: { x: number }
  racks: {
    rows: number
    rowZ0: number
    rowStep: number
    bays: number
    bayStep: number
    x0: number
    height: number
  }
  fence: { z: number }
  trees: { z: number; xs: number[] }
}

export interface TwinState {
  site: {
    code: string
    name: string
    kind: string
    city: string
    address: string
    capacity: number
  }
  clock: { minute: number; day: number; time: string }
  kpi: Kpi
  docks: Dock[]
  trucks: Truck[]
  forklifts: Forklift[]
  pallets: Pallet[]
  inventory: InventoryItem[]
  shipments: Shipment[]
  queue: QueueItem[]
  events: TwinEvent[]
  layout: Layout
}

/** Скачать CSV с бекенда (см. /api/export/*). */
export function downloadCsv(kind: string, site: string, query = ''): void {
  const url = `${API_BASE}/api/export/${kind}?site=${encodeURIComponent(site)}${query}`
  const link = document.createElement('a')
  link.href = url
  link.download = `${kind}-${site}.csv`
  document.body.appendChild(link)
  link.click()
  link.remove()
}