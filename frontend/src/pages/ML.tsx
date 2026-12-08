import { useCallback, useEffect, useRef, useState } from 'react'
import { API, apiFetch, getToken } from '../auth'

type Dataset = {
  id: number
  name: string
  classes: string[]
  description: string
  images: number
  labeled: number
  boxes: number
  created_by: string
}

type Box = { id?: number; label: string; x: number; y: number; w: number; h: number }
type ImageRow = {
  id: number
  filename: string
  width: number
  height: number
  status: string
  boxes: Box[]
}

type Run = {
  id: number
  dataset_id: number
  model: string
  epochs: number
  status: string
  progress: number
  stage: string
  metrics: Record<string, number> & {
    by_class?: Record<string, number>
    images?: number
    weights?: string
    curve?: { epoch: number; map50: number; box: number }[]
  }
  demo: boolean
}

type ModelRow = {
  id: number
  version: string
  name: string
  map50: number
  weights: string
  promoted: boolean
}

const TAB = ['datasets', 'runs', 'models'] as const
type Tab = (typeof TAB)[number]

export function ML() {
  const [tab, setTab] = useState<Tab>('datasets')
  const [stats, setStats] = useState<Record<string, number>>({})
  const [datasets, setDatasets] = useState<Dataset[]>([])
  const [openId, setOpenId] = useState<number | null>(null)

  const load = useCallback(() => {
    apiFetch('/api/ml/datasets').then((r) => r.json()).then(setDatasets).catch(() => undefined)
    apiFetch('/api/ml/stats').then((r) => r.json()).then(setStats).catch(() => undefined)
  }, [])

  useEffect(load, [load])

  if (openId !== null) {
    return <DatasetView id={openId} onBack={() => { setOpenId(null); load() }} />
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>ML-админка</h1>
          <p>Датасеты, разметка, обучение и реестр моделей</p>
        </div>
        <div className="page-badge">кадров: <b>{stats.images ?? 0}</b> · размечено: <b>{stats.labeled ?? 0}</b></div>
      </header>

      <div className="ml-tabs">
        {TAB.map((id) => (
          <button key={id} type="button" className={`ml-tab ${tab === id ? 'active' : ''}`}
            onClick={() => setTab(id)}>
            {id === 'datasets' ? 'Датасеты' : id === 'runs' ? 'Обучение' : 'Модели'}
          </button>
        ))}
      </div>

      {tab === 'datasets' ? (
        <Datasets datasets={datasets} onReload={load} onOpen={setOpenId} stats={stats} />
      ) : null}
      {tab === 'runs' ? <Runs datasets={datasets} /> : null}
      {tab === 'models' ? <Models /> : null}
    </div>
  )
}

function Datasets({ datasets, onReload, onOpen, stats }: {
  datasets: Dataset[]
  onReload: () => void
  onOpen: (id: number) => void
  stats: Record<string, number>
}) {
  const [name, setName] = useState('')
  const [classes, setClasses] = useState('truck,forklift,pallet')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  const create = async (event: React.FormEvent) => {
    event.preventDefault()
    setBusy(true)
    setError('')
    try {
      const response = await apiFetch('/api/ml/datasets', {
        method: 'POST',
        body: JSON.stringify({ name, classes: classes.split(',').map((c) => c.trim()).filter(Boolean) }),
      })
      const data = (await response.json()) as { detail?: string }
      if (!response.ok) throw new Error(data.detail ?? 'не удалось создать')
      setName('')
      onReload()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'ошибка')
    } finally {
      setBusy(false)
    }
  }

  return (
    <>
      <section className="panel card ml-create">
        <div className="card-head">
          <div className="card-title">Новый датасет</div>
          <span className="card-sub">классы — через запятую</span>
        </div>
        <form onSubmit={create} className="ml-form">
          <input value={name} onChange={(e) => setName(e.target.value)}
            placeholder="например: двор, ночная смена" required minLength={2} />
          <input value={classes} onChange={(e) => setClasses(e.target.value)} placeholder="truck,forklift,pallet" />
          <button type="submit" className="btn" disabled={busy}>{busy ? 'Создаём…' : 'Создать'}</button>
        </form>
        {error ? <div className="action-error">{error}</div> : null}
      </section>

      <div className="ml-stats">
        <div className="ml-stat"><b>{datasets.length}</b><span>датасетов</span></div>
        <div className="ml-stat"><b>{stats.images ?? 0}</b><span>кадров</span></div>
        <div className="ml-stat"><b>{stats.labeled ?? 0}</b><span>с разметкой</span></div>
        <div className="ml-stat"><b>{stats.models ?? 0}</b><span>версий моделей</span></div>
        <div className="ml-stat"><b>{stats.promoted ?? 0}</b><span>в проде</span></div>
      </div>

      <div className="ml-datasets">
        {datasets.map((ds) => (
          <button key={ds.id} type="button" className="ml-dataset" onClick={() => onOpen(ds.id)}>
            <div className="ml-dataset-top">
              <b>{ds.name}</b>
              <span className="chip">{ds.images} кадров</span>
            </div>
            <div className="ml-dataset-classes">{ds.classes.map((c) => <span key={c}>{c}</span>)}</div>
            <div className="ml-dataset-bottom">
              <em>размечено {ds.labeled} из {ds.images}</em>
              <em>{ds.boxes} боксов</em>
            </div>
          </button>
        ))}
        {datasets.length === 0 ? <div className="page-empty">Датасетов пока нет — создайте первый.</div> : null}
      </div>
    </>
  )
}

function DatasetView({ id, onBack }: { id: number; onBack: () => void }) {
  const [data, setData] = useState<{ dataset: Dataset; images: ImageRow[] } | null>(null)
  const [selected, setSelected] = useState<ImageRow | null>(null)
  const [uploading, setUploading] = useState(false)
  const input = useRef<HTMLInputElement | null>(null)

  const load = useCallback(() => {
    apiFetch(`/api/ml/datasets/${id}/images`).then((r) => r.json()).then(setData).catch(() => undefined)
  }, [id])

  useEffect(load, [load])

  const upload = async (files: FileList | null) => {
    if (!files || files.length === 0) return
    setUploading(true)
    const form = new FormData()
    Array.from(files).forEach((file) => form.append('files', file))
    await apiFetch(`/api/ml/datasets/${id}/images`, { method: 'POST', body: form })
    setUploading(false)
    if (input.current) input.current.value = ''
    load()
  }

  if (!data) return <div className="page"><div className="page-empty">Загрузка…</div></div>

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <button type="button" className="ml-back" onClick={onBack}>← Все датасеты</button>
          <h1>{data.dataset.name}</h1>
          <p>{data.dataset.classes.join(' · ')} · кадров {data.images.length}</p>
        </div>
        <div className="ml-head-actions">
          <button
            type="button"
            className="btn btn-ghost"
            onClick={() => window.open(`/?capture=1&ml=${id}`, '_blank')}
          >
            Сгенерировать из 3D-сцены
          </button>
          <div className="page-badge">
            размечено: <b>{data.images.filter((i) => i.status !== 'unlabeled').length}</b> из {data.images.length}
          </div>
        </div>
      </header>

      <section className="panel card ml-upload">
        <div className="card-head">
          <div className="card-title">Добавить кадры</div>
          <span className="card-sub">jpg, png, webp · до 12 МБ на файл</span>
        </div>
        <div className="ml-upload-row">
          <input ref={input} type="file" accept="image/*" multiple
            onChange={(e) => upload(e.target.files)} />
          <span className="muted">{uploading ? 'Загружаем…' : 'Можно выбрать сразу несколько'}</span>
        </div>
      </section>

      <div className="ml-images">
        {data.images.map((image) => (
          <button key={image.id} type="button" className="ml-image" onClick={() => setSelected(image)}>
            <img src={`${API}/api/ml/images/${image.id}/file?token=${getToken() ?? ''}`} alt={image.filename} loading="lazy" />
            <span className={`ml-image-status ${image.status}`}>
              {image.status === 'labeled' ? `${image.boxes.length} бокс.` : 'без разметки'}
            </span>
          </button>
        ))}
        {data.images.length === 0 ? (
          <div className="page-empty">Кадров нет. Загрузите фотографии склада, машин или паллет.</div>
        ) : null}
      </div>

      {selected ? (
        <Labeler
          image={selected}
          classes={data.dataset.classes}
          onClose={() => setSelected(null)}
          onSaved={() => { setSelected(null); load() }}
        />
      ) : null}
    </div>
  )
}

function Labeler({ image, classes, onClose, onSaved }: {
  image: ImageRow
  classes: string[]
  onClose: () => void
  onSaved: () => void
}) {
  const [boxes, setBoxes] = useState<Box[]>(image.boxes.map((b) => ({ ...b })))
  const [label, setLabel] = useState(classes[0] ?? 'truck')
  const [draft, setDraft] = useState<{ x: number; y: number; w: number; h: number } | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const stage = useRef<HTMLDivElement | null>(null)

  const point = (event: React.MouseEvent) => {
    const rect = stage.current?.getBoundingClientRect()
    if (!rect) return { x: 0, y: 0 }
    return {
      x: Math.min(1, Math.max(0, (event.clientX - rect.left) / rect.width)),
      y: Math.min(1, Math.max(0, (event.clientY - rect.top) / rect.height)),
    }
  }

  const onDown = (event: React.MouseEvent) => {
    const p = point(event)
    setDraft({ x: p.x, y: p.y, w: 0, h: 0 })
  }
  const onMove = (event: React.MouseEvent) => {
    if (!draft) return
    const p = point(event)
    setDraft({
      x: Math.min(draft.x, p.x),
      y: Math.min(draft.y, p.y),
      w: Math.abs(p.x - draft.x),
      h: Math.abs(p.y - draft.y),
    })
  }
  const onUp = () => {
    if (draft && draft.w > 0.01 && draft.h > 0.01) {
      setBoxes((prev) => [...prev, { label, ...draft }])
    }
    setDraft(null)
  }

  const save = async () => {
    setBusy(true)
    setError('')
    try {
      const response = await apiFetch(`/api/ml/images/${image.id}/annotations`, {
        method: 'PUT',
        body: JSON.stringify({ boxes: boxes.map(({ label: l, x, y, w, h }) => ({ label: l, x, y, w, h })) }),
      })
      const data = (await response.json()) as { detail?: string }
      if (!response.ok) throw new Error(data.detail ?? 'не сохранилось')
      onSaved()
    } catch (e) {
      setError(e instanceof Error ? e.message : 'ошибка')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer panel ml-labeler" onClick={(e) => e.stopPropagation()}>
        <header className="drawer-head">
          <div>
            <code>разметка</code>
            <h2>{image.filename}</h2>
            <span className="muted">{image.width}×{image.height}</span>
          </div>
          <button type="button" className="drawer-close" onClick={onClose}>✕</button>
        </header>

        <div className="ml-classes">
          {classes.map((c) => (
            <button key={c} type="button" className={`ml-class ${label === c ? 'active' : ''}`}
              onClick={() => setLabel(c)}>{c}</button>
          ))}
        </div>

        <div
          ref={stage}
          className="ml-stage"
          onMouseDown={onDown}
          onMouseMove={onMove}
          onMouseUp={onUp}
          onMouseLeave={onUp}
        >
          <img src={`${API}/api/ml/images/${image.id}/file?token=${getToken() ?? ''}`} alt={image.filename} draggable={false} />
          {boxes.map((box, index) => (
            <div key={index} className="ml-box" style={{
              left: `${box.x * 100}%`, top: `${box.y * 100}%`,
              width: `${box.w * 100}%`, height: `${box.h * 100}%`,
            }}>
              <span>{box.label}</span>
              <button type="button" onClick={(e) => {
                e.stopPropagation()
                setBoxes((prev) => prev.filter((_, i) => i !== index))
              }}>×</button>
            </div>
          ))}
          {draft ? (
            <div className="ml-box draft" style={{
              left: `${draft.x * 100}%`, top: `${draft.y * 100}%`,
              width: `${draft.w * 100}%`, height: `${draft.h * 100}%`,
            }} />
          ) : null}
        </div>

        <div className="ml-labeler-hint">Зажмите кнопку мыши и обведите объект. Класс выбирается сверху.</div>
        {error ? <div className="action-error">{error}</div> : null}

        <div className="drawer-actions">
          <button type="button" className="btn btn-ghost" onClick={onClose}>Отмена</button>
          <button type="button" className="btn" disabled={busy} onClick={save}>
            {busy ? 'Сохраняем…' : `Сохранить (${boxes.length})`}
          </button>
        </div>
      </aside>
    </div>
  )
}

function Runs({ datasets }: { datasets: Dataset[] }) {
  const [runs, setRuns] = useState<Run[]>([])
  const [datasetId, setDatasetId] = useState<string>(datasets[0]?.id?.toString() ?? '')
  const [epochs, setEpochs] = useState(14)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [forceId, setForceId] = useState<number | null>(null)

  const load = useCallback(() => {
    apiFetch('/api/ml/runs').then((r) => r.json()).then(setRuns).catch(() => undefined)
  }, [])

  useEffect(load, [load])
  useEffect(() => {
    const active = runs.some((r) => r.status === 'queued' || r.status === 'running')
    if (!active) return
    const timer = window.setInterval(load, 1500)
    return () => window.clearInterval(timer)
  }, [runs, load])

  const start = async (event: React.FormEvent) => {
    event.preventDefault()
    setError('')
    setNotice('')
    const response = await apiFetch('/api/ml/runs', {
      method: 'POST',
      body: JSON.stringify({ dataset_id: Number(datasetId), epochs }),
    })
    const data = (await response.json()) as { detail?: string }
    if (!response.ok) { setError(data.detail ?? 'не удалось запустить'); return }
    load()
  }

  const promote = async (runId: number, force = false) => {
    setError('')
    setNotice('')
    const response = await apiFetch(`/api/ml/runs/${runId}/promote`, {
      method: 'POST',
      body: JSON.stringify({ force }),
    })
    const data = (await response.json()) as { detail?: string; version?: string; map50?: number }
    if (!response.ok) {
      setError(data.detail ?? 'не удалось')
      if (!force) setForceId(runId)
      return
    }
    setForceId(null)
    setNotice(`В прод ушла версия ${data.version} (mAP@0.5 = ${data.map50})`)
  }

  return (
    <>
      <section className="panel card">
        <div className="card-head">
          <div className="card-title">Новое обучение</div>
          <span className="card-sub">YOLO на размеченных кадрах · CPU · отчёт по эпохам</span>
        </div>
        <form className="ml-form" onSubmit={start}>
          <select value={datasetId} onChange={(e) => setDatasetId(e.target.value)}>
            {datasets.map((ds) => (
              <option key={ds.id} value={ds.id}>{ds.name} · {ds.labeled} размечено</option>
            ))}
          </select>
          <input type="number" min={1} max={200} value={epochs}
            onChange={(e) => setEpochs(Number(e.target.value))} />
          <button type="submit" className="btn">Запустить</button>
        </form>
        {error ? <div className="action-error">{error}</div> : null}
        {notice ? <div className="action-notice">{notice}</div> : null}
      </section>

      <div className="ml-runs">
        {runs.map((run) => (
          <article key={run.id} className="panel card ml-run">
            <div className="ml-run-head">
              <div>
                <b>Запуск #{run.id}</b>
                <span className="muted"> · {run.model} · {run.epochs} эпох</span>
              </div>
              <span className={`chip ${run.status === 'done' ? '' : run.status === 'failed' ? 'warn' : ''}`}>
                {run.status === 'queued' ? 'в очереди' : run.status === 'running' ? 'идёт' :
                 run.status === 'done' ? 'готово' : run.status === 'cancelled' ? 'отменено' : 'ошибка'}
              </span>
              <span className={`chip ${run.demo ? 'warn' : ''}`}>{run.demo ? 'демо-расчёт' : 'YOLO'}</span>
            </div>

            <div className="ml-progress"><i style={{ width: `${run.progress}%` }} /></div>
            <div className="ml-run-stage">{run.stage} · {run.progress}%</div>

            {run.status === 'done' && run.metrics.map50 ? (
              <>
                <div className="ml-metrics">
                  <div><b>{run.metrics.map50}</b><span>mAP@0.5</span></div>
                  <div><b>{run.metrics.map50_95}</b><span>mAP@0.5:0.95</span></div>
                  <div><b>{run.metrics.precision}</b><span>precision</span></div>
                  <div><b>{run.metrics.recall}</b><span>recall</span></div>
                </div>
                {run.metrics.by_class ? (
                  <div className="ml-byclass">
                    {Object.entries(run.metrics.by_class).map(([name, value]) => (
                      <div key={name}>
                        <span>{name}</span>
                        <div className="ml-bar"><i style={{ width: `${Math.round(value * 100)}%` }} /></div>
                        <b>{value}</b>
                      </div>
                    ))}
                  </div>
                ) : null}
                {run.metrics.curve ? <Curve points={run.metrics.curve} /> : null}

                <div className="ml-run-actions">
                  <button type="button" className="btn btn-small" onClick={() => promote(run.id)}>
                    В прод
                  </button>
                  {forceId === run.id ? (
                    <button type="button" className="btn btn-small btn-ghost" onClick={() => promote(run.id, true)}>
                      Всё равно в прод
                    </button>
                  ) : null}
                  {run.metrics.images ? (
                    <span className="muted">кадров в обучении: {run.metrics.images}</span>
                  ) : null}
                </div>
              </>
            ) : null}
          </article>
        ))}
        {runs.length === 0 ? <div className="page-empty">Запусков ещё не было.</div> : null}
      </div>
    </>
  )
}

function Curve({ points }: { points: { epoch: number; map50: number; box: number }[] }) {
  if (points.length < 2) return null
  const width = 420
  const height = 90
  const maxBox = Math.max(...points.map((p) => p.box), 0.001)
  const x = (i: number) => (i / (points.length - 1)) * width
  const yMap = (v: number) => height - v * height
  const yBox = (v: number) => height - (v / maxBox) * height

  const mapPath = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${yMap(p.map50).toFixed(1)}`).join(' ')
  const boxPath = points.map((p, i) => `${i ? 'L' : 'M'}${x(i).toFixed(1)},${yBox(p.box).toFixed(1)}`).join(' ')

  return (
    <div className="ml-curve">
      <svg viewBox={`0 0 ${width} ${height}`} preserveAspectRatio="none" role="img"
        aria-label="Динамика обучения по эпохам">
        <path d={boxPath} fill="none" stroke="#cbd5e1" strokeWidth="1.5" strokeDasharray="4 3" />
        <path d={mapPath} fill="none" stroke="#2563eb" strokeWidth="2" />
      </svg>
      <div className="ml-curve-legend">
        <span><i className="map" /> mAP@0.5 по эпохам</span>
        <span><i className="box" /> loss (пунктир)</span>
        <span>{points.length} эпох</span>
      </div>
    </div>
  )
}

function Models() {
  const [models, setModels] = useState<ModelRow[]>([])
  useEffect(() => {
    apiFetch('/api/ml/models').then((r) => r.json()).then(setModels).catch(() => undefined)
  }, [])

  return (
    <div className="panel card">
      <div className="card-head">
        <div className="card-title">Реестр моделей</div>
        <span className="card-sub">в проде — не больше одной версии</span>
      </div>
      <table className="grid-table">
        <thead><tr><th>Версия</th><th>Модель</th><th>mAP@0.5</th><th>Веса</th><th>Статус</th></tr></thead>
        <tbody>
          {models.map((m) => (
            <tr key={m.id}>
              <td className="mono">{m.version}</td>
              <td>{m.name}</td>
              <td>{m.map50}</td>
              <td className="mono ml-weights">{m.weights ? m.weights.split(/[\\/]/).pop() : '—'}</td>
              <td><span className={`chip ${m.promoted ? '' : 'warn'}`}>{m.promoted ? 'в проде' : 'архив'}</span></td>
            </tr>
          ))}
        </tbody>
      </table>
      {models.length === 0 ? <div className="page-empty">Моделей нет: сначала обучите и отправьте в прод.</div> : null}
    </div>
  )
}
