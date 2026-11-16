import { useEffect, useState } from 'react'
import { API_BASE, downloadCsv } from '../api'

type Inbound = {
  code: string
  supplier: string
  pallets: number
  status: 'expected' | 'arrived' | 'unloading' | 'done'
  dock: string | null
  eta: string | null
  arrived: string | null
  done: string | null
  cycle: number | null
}

type Response = {
  items: Inbound[]
  expected: number
  unloading: number
  done_today: number
}

const STATUS_RU: Record<string, string> = {
  expected: 'ожидается',
  arrived: 'на КПП',
  unloading: 'разгрузка',
  done: 'размещено',
}

export function InboundPage({ site, role }: { site: string; role: string }) {
  const canAct = role !== 'viewer'
  const [data, setData] = useState<Response | null>(null)
  const [refresh, setRefresh] = useState(0)
  const [busy, setBusy] = useState<string | null>(null)
  const [notice, setNotice] = useState('')

  const accept = async (code: string) => {
    setBusy(code)
    try {
      const response = await fetch(`${API_BASE}/api/actions/accept-inbound`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ site, code, actor: role === 'viewer' ? 'Наблюдатель' : 'Диспетчер' }),
      })
      const payload = (await response.json()) as { pallets?: number; detail?: string }
      if (!response.ok) setNotice(payload.detail ?? 'не удалось принять')
      else {
        setNotice(`${code}: принято, паллет ${payload.pallets ?? 0}`)
        setRefresh((v) => v + 1)
      }
    } catch {
      setNotice('сервер недоступен')
    } finally {
      setBusy(null)
    }
  }

  useEffect(() => {
    let alive = true
    const load = () => {
      fetch(`${API_BASE}/api/inbound?site=${site}`)
        .then((r) => r.json() as Promise<Response>)
        .then((payload) => { if (alive) setData(payload) })
        .catch(() => undefined)
    }
    load()
    const timer = window.setInterval(load, 3000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [site, refresh])

  const items = data?.items ?? []

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Приёмка</h1>
          <p>Что приходит на склад: ожидание машины, разгрузка и размещение паллет</p>
        </div>
        <div className="page-badge">
          в пути: <b>{data?.expected ?? 0}</b> · на разгрузке: <b>{data?.unloading ?? 0}</b>
        </div>
      </header>

      <div className="toolbar">
        <button type="button" className="btn btn-ghost" onClick={() => downloadCsv('inbound', site)}>
          Экспорт CSV
        </button>
      </div>

      {notice ? (
        <div className="toolbar">
          <span className="action-notice">{notice}</span>
        </div>
      ) : null}

      <div className="kpi-row">
        <div className="panel kpi-tile">
          <span>ожидается машин</span>
          <b>{data?.expected ?? 0}</b>
        </div>
        <div className="panel kpi-tile">
          <span>разгружается сейчас</span>
          <b>{data?.unloading ?? 0}</b>
        </div>
        <div className="panel kpi-tile">
          <span>размещено (последние)</span>
          <b>{data?.done_today ?? 0}</b>
        </div>
      </div>

      <div className="panel table-card">
        <table className="grid-table">
          <thead>
            <tr>
              <th>Поступление</th>
              <th>Поставщик</th>
              <th>Паллет</th>
              <th>Ожидается</th>
              <th>Прибыл</th>
              <th>Цикл</th>
              <th>Размещено</th>
              <th>Статус</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.code}>
                <td className="mono">{item.code}</td>
                <td>{item.supplier}</td>
                <td className="num">{item.pallets}</td>
                <td className="num">{item.eta ?? '—'}</td>
                <td className="num">{item.arrived ?? '—'}</td>
                <td className="num">{item.cycle != null ? `${item.cycle} мин` : '—'}</td>
                <td className="num">{item.done ?? '—'}</td>
                <td>
                  <span className={`chip ${item.status === 'done' ? ''
                    : item.status === 'unloading' ? 'info' : 'warn'}`}>
                    {STATUS_RU[item.status] ?? item.status}
                  </span>
                </td>
                <td>
                  {canAct && item.status !== 'done' ? (
                    <button
                      type="button"
                      className="btn btn-small"
                      disabled={busy === item.code}
                      onClick={() => accept(item.code)}
                    >
                      {busy === item.code ? '…' : 'Принять'}
                    </button>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {items.length === 0 ? <div className="page-empty">Поступлений пока нет</div> : null}
      </div>

      <p className="page-note">
        Поступление проходит путь: ожидание → КПП → разгрузка у свободного дока →
        размещение. После размещения паллеты появляются на полу склада и в остатках.
      </p>
    </div>
  )
}
