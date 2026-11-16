import { useEffect, useState } from 'react'
import { API_BASE, downloadCsv } from '../api'

type Item = {
  code: string
  name: string
  category: string
  qty: number
  reorder_level: number
  status: 'ok' | 'low'
  pallets: number
  share: number
}

type Response = {
  items: Item[]
  total_qty: number
  low_count: number
  capacity: number
}

export function Inventory({ site, focus }: { site: string; focus?: string }) {
  const [data, setData] = useState<Response | null>(null)
  const [query, setQuery] = useState(focus ?? '')
  const [onlyLow, setOnlyLow] = useState(false)

  useEffect(() => {
    if (focus) setQuery(focus)
  }, [focus])

  useEffect(() => {
    let alive = true
    const load = () => {
      const params = new URLSearchParams({ site, q: query, only_low: String(onlyLow) })
      fetch(`${API_BASE}/api/inventory?${params}`)
        .then((r) => r.json() as Promise<Response>)
        .then((payload) => { if (alive) setData(payload) })
        .catch(() => undefined)
    }
    load()
    const timer = window.setInterval(load, 3000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [site, query, onlyLow])

  const items = data?.items ?? []
  const low = data?.low_count ?? 0
  const maxQty = Math.max(1, ...items.map((i) => i.qty))

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Товары</h1>
          <p>Остатки по SKU, точки заказа и паллеты на полу склада</p>
        </div>
        <div className="page-badge">
          дефицит: <b>{low}</b> · всего {data?.total_qty.toLocaleString('ru-RU') ?? 0} ед.
        </div>
      </header>

      <div className="toolbar">
        <input
          className="search-input"
          placeholder="Поиск по названию или коду…"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <label className="capture-toggle">
          <input type="checkbox" checked={onlyLow} onChange={(e) => setOnlyLow(e.target.checked)} />
          только дефицит
        </label>
        <button type="button" className="btn btn-ghost" onClick={() => downloadCsv('inventory', site)}>
          Экспорт CSV
        </button>
      </div>

      <div className="panel table-card">
        <table className="grid-table">
          <thead>
            <tr>
              <th>SKU</th>
              <th>Название</th>
              <th>Категория</th>
              <th>Остаток</th>
              <th>Точка заказа</th>
              <th>Заполнение</th>
              <th>Паллет на полу</th>
              <th>Статус</th>
            </tr>
          </thead>
          <tbody>
            {items.map((item) => (
              <tr key={item.code}>
                <td className="mono">{item.code}</td>
                <td>{item.name}</td>
                <td className="muted">{item.category}</td>
                <td className="num">{item.qty}</td>
                <td className="num">{item.reorder_level}</td>
                <td>
                  <div className="bar bar-wide">
                    <i style={{ width: `${Math.min(100, (item.qty / maxQty) * 100)}%` }} />
                  </div>
                </td>
                <td className="num">{item.pallets}</td>
                <td>
                  <span className={`chip ${item.status === 'low' ? 'warn' : ''}`}>
                    {item.status === 'low' ? 'ниже нормы' : 'в наличии'}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {items.length === 0 ? <div className="page-empty">Ничего не найдено</div> : null}
      </div>
    </div>
  )
}
