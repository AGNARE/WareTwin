import { useEffect, useMemo, useState } from 'react'
import { API_BASE, downloadCsv } from '../api'

type Point = {
  minute: number
  time: string
  on_time: number
  dwell: number
  trucks: number
  docks: number
  stock: number
  outbound: number
}

function Line({
  values, color, min, max, unit,
}: {
  values: number[]
  color: string
  min: number
  max: number
  unit: string
}) {
  const width = 640
  const height = 150
  const pad = 8

  if (values.length < 2) return <div className="page-empty">Мало данных</div>

  const span = Math.max(max - min, 0.001)
  const step = (width - pad * 2) / (values.length - 1)
  const points = values.map((value, index) => {
    const x = pad + index * step
    const y = height - pad - ((value - min) / span) * (height - pad * 2)
    return `${x.toFixed(1)},${y.toFixed(1)}`
  })

  const area = `M ${pad},${height - pad} L ${points.join(' L ')} L ${width - pad},${height - pad} Z`

  return (
    <svg className="chart" viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none">
      <line x1={pad} y1={height - pad} x2={width - pad} y2={height - pad} className="chart-axis" />
      <line x1={pad} y1={pad} x2={pad} y2={height - pad} className="chart-axis" />
      <path d={area} fill={color} opacity="0.12" />
      <polyline points={points.join(' ')} fill="none" stroke={color} strokeWidth="2"
        strokeLinejoin="round" strokeLinecap="round" />
      <text x={pad + 4} y={pad + 10} className="chart-label">{max.toFixed(0)}{unit}</text>
      <text x={pad + 4} y={height - pad - 4} className="chart-label">{min.toFixed(0)}{unit}</text>
    </svg>
  )
}

export function Analytics({ site }: { site: string }) {
  const [points, setPoints] = useState<Point[]>([])

  useEffect(() => {
    let alive = true
    const load = () => {
      fetch(`${API_BASE}/api/analytics?site=${site}&points=288`)
        .then((r) => r.json() as Promise<{ points: Point[] }>)
        .then((data) => { if (alive) setPoints(data.points) })
        .catch(() => undefined)
    }
    load()
    const timer = window.setInterval(load, 5000)
    return () => { alive = false; window.clearInterval(timer) }
  }, [site])

  const stats = useMemo(() => {
    if (points.length === 0) return null
    const avg = (list: number[]) => list.reduce((a, b) => a + b, 0) / list.length
    const last = points[points.length - 1]
    return {
      onTimeAvg: avg(points.map((p) => p.on_time)),
      dwellAvg: avg(points.map((p) => p.dwell)),
      outbound: last.outbound,
      stock: last.stock,
      from: points[0].time,
      to: last.time,
      count: points.length,
    }
  }, [points])

  const onTime = points.map((p) => p.on_time)
  const dwell = points.map((p) => p.dwell)
  const stock = points.map((p) => p.stock)

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Аналитика</h1>
          <p>
            Динамика KPI по площадке {site}
            {stats ? ` · ${stats.from}–${stats.to} · ${stats.count} точек` : ''}
          </p>
        </div>
      </header>

      <div className="kpi-row">
        <div className="panel kpi-tile">
          <span>доставка в срок (среднее)</span>
          <b>{stats ? stats.onTimeAvg.toFixed(1) : '—'}%</b>
        </div>
        <div className="panel kpi-tile">
          <span>цикл погрузки (среднее)</span>
          <b>{stats ? stats.dwellAvg.toFixed(1) : '—'} мин</b>
        </div>
        <div className="panel kpi-tile">
          <span>отгрузок за окно</span>
          <b>{stats ? stats.outbound : '—'}</b>
        </div>
        <div className="panel kpi-tile">
          <span>запас сейчас</span>
          <b>{stats ? stats.stock.toLocaleString('ru-RU') : '—'}</b>
        </div>
      </div>

      <div className="charts">
        <section className="panel chart-card">
          <div className="card-head">
            <div className="card-title">Доставка в срок</div>
            <span className="card-sub">%</span>
          </div>
          <Line
            values={onTime}
            color="#2563eb"
            min={Math.min(70, ...onTime)}
            max={100}
            unit="%"
          />
        </section>

        <section className="panel chart-card">
          <div className="card-head">
            <div className="card-title">Цикл погрузки</div>
            <span className="card-sub">минуты</span>
          </div>
          <Line
            values={dwell}
            color="#f59e0b"
            min={0}
            max={Math.max(40, ...dwell)}
            unit="м"
          />
        </section>

        <section className="panel chart-card">
          <div className="card-head">
            <div className="card-title">Запас на складе</div>
            <span className="card-sub">единиц</span>
          </div>
          <Line
            values={stock}
            color="#12a594"
            min={Math.min(...stock)}
            max={Math.max(...stock)}
            unit=""
          />
        </section>
      </div>

      <p className="page-note">
        Точки пишутся каждые 5 модельных минут. История за сутки создаётся при
        инициализации склада, дальше данные добавляет симулятор.
      </p>
    </div>
  )
}
