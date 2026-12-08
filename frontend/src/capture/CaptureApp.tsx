/** Генератор синтетического датасета + проверка кадра обученным детектором. */
import { Canvas, useFrame, useThree } from '@react-three/fiber'
import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import * as THREE from 'three'
import { API_BASE, type TwinState } from '../api'
import { Ground, Racks, SiteFence, Warehouse } from '../scene/Environment'
import { Forklift, PalletStack, Truck } from '../scene/Vehicles'
import { useTwin } from '../useTwin'
import { CLASSES as SCENE_CLASSES, collectLabels, type Label } from './boxes'
import { API, getToken } from '../auth'
import { LIGHT, randomPose, type Pose } from './pose'

type Shot = { url: string; labels: Label[]; width: number; height: number }
type Stats = { images: number; instances: number; per_class: Record<string, number> }
type Detection = { cls: number; name: string; conf: number; bbox: number[] }

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

function CameraDriver({ pose, onReady }: { pose: Pose; onReady: () => void }) {
  const { camera } = useThree()
  const frames = useRef(0)

  useEffect(() => {
    const cam = camera as THREE.PerspectiveCamera
    cam.position.set(...pose.position)
    cam.fov = pose.fov
    cam.near = 0.5
    cam.far = 700
    cam.lookAt(new THREE.Vector3(...pose.target))
    cam.updateProjectionMatrix()
    frames.current = 0
  }, [pose, camera])

  // ждём несколько реальных кадров, иначе toDataURL вернёт прошлый ракурс
  useFrame(() => {
    if (frames.current < 3) {
      frames.current += 1
      if (frames.current === 3) onReady()
    }
  })

  return null
}

function Shooter({ register }: { register: (fn: () => Shot | null) => void }) {
  const { camera, gl, size, scene } = useThree()

  useEffect(() => {
    register(() => {
      try {
        const url = gl.domElement.toDataURL('image/png')
        const labels = collectLabels(
          scene,
          camera as THREE.PerspectiveCamera,
          size.width,
          size.height,
        )
        return { url, labels, width: size.width, height: size.height }
      } catch {
        return null
      }
    })
  }, [register, camera, gl, size, scene])

  return null
}

function SceneContent({ state, pose, register, onReady }: {
  state: TwinState
  pose: Pose
  register: (fn: () => Shot | null) => void
  onReady: () => void
}) {
  const light = LIGHT[pose.preset]

  return (
    <>
      <color attach="background" args={[light.bg]} />
      <ambientLight intensity={light.ambient} />
      <hemisphereLight args={['#ffffff', '#cbd5e1', light.ambient * 0.5]} />
      <directionalLight
        position={[38, 82, 26]}
        intensity={light.sun}
        color={light.sunColor}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-camera-left={-90}
        shadow-camera-right={90}
        shadow-camera-top={90}
        shadow-camera-bottom={-90}
      />

      <CameraDriver pose={pose} onReady={onReady} />
      <Shooter register={register} />

      <Ground layout={state.layout} />
      <Warehouse layout={state.layout} docks={state.docks} />
      <Racks layout={state.layout} />
      <SiteFence layout={state.layout} />

      {state.pallets.map((p) => (
        <PalletStack key={p.code} pallet={p} />
      ))}
      {state.forklifts.map((f) => (
        <Forklift key={f.code} forklift={f} immediate />
      ))}
      {state.trucks.map((t) => (
        <Truck key={t.code} truck={t} immediate />
      ))}
    </>
  )
}

export function CaptureApp() {
  const { states } = useTwin()
  const state = states['WH-01'] ?? Object.values(states)[0]
  // ?ml=<dataset> — кадры уходят в ML-датасет с авторазметкой из сцены
  const mlTarget = useMemo(
    () => Number(new URLSearchParams(window.location.search).get('ml')) || 0, [])

  const [pose, setPose] = useState<Pose>(() => randomPose())
  const [shot, setShot] = useState<Shot | null>(null)
  const [stats, setStats] = useState<Stats | null>(null)
  const [detections, setDetections] = useState<Detection[]>([])
  const [queue, setQueue] = useState(0)
  const [busy, setBusy] = useState(false)
  const [useCv, setUseCv] = useState(true)
  const [fixedCamera, setFixedCamera] = useState(false)
  const [live, setLive] = useState(false)
  const [log, setLog] = useState<string[]>([])

  const shootRef = useRef<(() => Shot | null) | null>(null)
  const waiters = useRef<(() => void)[]>([])
  const handleReady = useCallback(() => {
    const pending = waiters.current.splice(0)
    pending.forEach((resolve) => resolve())
  }, [])
  const waitNextFrame = useCallback(() => new Promise<void>((resolve) => {
    waiters.current.push(resolve)
    window.setTimeout(resolve, 2000) // страховка, если сцена не отрисуется
  }), [])
  const register = useCallback((fn: () => Shot | null) => {
    shootRef.current = fn
  }, [])

  const pushLog = useCallback((line: string) => {
    setLog((prev) => [line, ...prev].slice(0, 12))
  }, [])

  const loadStats = useCallback(async () => {
    try {
      const response = await fetch(`${API_BASE}/api/dataset/stats`)
      setStats((await response.json()) as Stats)
    } catch {
      /* сервер недоступен */
    }
  }, [])

  useEffect(() => {
    void loadStats()
  }, [loadStats])

  const runDetect = useCallback(async (current: Shot, currentPose: Pose) => {
    if (!state) return
    try {
      const response = await fetch(`${API_BASE}/api/cv/detect`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          image: current.url,
          site: state.site.code,
          pose: {
            position: currentPose.position,
            target: currentPose.target,
            fov: currentPose.fov,
            width: current.width,
            height: current.height,
          },
        }),
      })
      const data = (await response.json()) as {
        detections?: Detection[]
        hits?: { dock: string; name: string; conf: number; confirmed?: boolean }[]
        tracks?: { id: number; name: string; zone: string | null; dwell: number }[]
        error?: string
      }
      if (data.error) {
        pushLog(`детектор: ${data.error}`)
        return
      }
      const found = data.detections ?? []
      setDetections(found)
      const hits = (data.hits ?? [])
        .map((h) => `${h.name}@${h.dock}${h.confirmed ? ' ✓' : ''}`)
        .join(', ')
      const tracks = (data.tracks ?? [])
        .slice(0, 6)
        .map((t) => `#${t.id} ${t.name}${t.zone ? `@${t.zone}` : ''}`)
        .join(', ')
      pushLog(`детектор: ${found.length} объектов${hits ? ` · зоны: ${hits}` : ''}`)
      if (tracks) pushLog(`треки: ${tracks}`)
    } catch {
      pushLog('детектор недоступен')
    }
  }, [pushLog, state])

  const runningRef = useRef(false)

  const captureAt = useCallback(async (next: Pose, save = true) => {
    if (runningRef.current) return // защита от параллельных циклов
    runningRef.current = true
    // при фиксированной камере ракурс не меняется — так работает реальное CCTV
    // и только так трекинг объектов имеет смысл
    setPose((current) => (fixedCamera ? current : next))
    setBusy(true)
    await waitNextFrame() // ждём, пока сцена реально отрисует новый ракурс
    const current = shootRef.current?.()
    if (!current) {
      setBusy(false)
      runningRef.current = false
      return
    }
    setShot(current)
    setDetections([])
    pushLog(`кадр: ${current.labels.length} размечено · ${Math.round(current.width)}×${Math.round(current.height)}`)

    if (mlTarget) {
      try {
        const response = await fetch(`${API}/api/ml/datasets/${mlTarget}/frames`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${getToken() ?? ''}`,
          },
          body: JSON.stringify({
            image: current.url,
            width: current.width,
            height: current.height,
            tags: state?.site.code ?? '',
            boxes: current.labels.map((label) => ({
              label: SCENE_CLASSES[label.cls],
              cx: label.cx,
              cy: label.cy,
              w: label.w,
              h: label.h,
            })),
          }),
        })
        const data = (await response.json()) as { boxes?: number; detail?: string }
        pushLog(response.ok
          ? `в ML-датасет: +1 кадр, ${data.boxes ?? 0} боксов`
          : `ML: ${data.detail ?? 'ошибка'}`)
      } catch {
        pushLog('ML: не удалось отправить кадр')
      }
    }

    if (!save) {
      if (useCv) await runDetect(current, next)
      setBusy(false)
      runningRef.current = false
      return
    }

    try {
      await fetch(`${API_BASE}/api/dataset/frame`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          image: current.url,
          labels: current.labels,
          meta: {
            site: state?.site.code,
            time: state?.clock.time,
            preset: next.preset,
            pose: { position: next.position, target: next.target, fov: next.fov },
            size: { width: current.width, height: current.height },
          },
        }),
      })
      void loadStats()
    } catch {
      pushLog('ошибка сохранения кадра')
    }

    if (useCv) {
      await runDetect(current, next)
    }
    setBusy(false)
    runningRef.current = false
  }, [fixedCamera, loadStats, pushLog, runDetect, state, useCv, waitNextFrame])

  // цикл очереди не должен перезапускаться при каждом обновлении состояния
  const captureRef = useRef(captureAt)
  useEffect(() => {
    captureRef.current = captureAt
  }, [captureAt])

  useEffect(() => {
    if (queue <= 0) return
    let cancelled = false
    ;(async () => {
      for (let i = 0; i < queue && !cancelled; i += 1) {
        await captureRef.current(randomPose())
      }
      if (!cancelled) setQueue(0)
    })()
    return () => { cancelled = true }
  }, [queue])

  // живой режим: камера "смотрит" непрерывно, кадры не пишутся в датасет
  const liveRef = useRef(captureAt)
  useEffect(() => { liveRef.current = captureAt }, [captureAt])

  useEffect(() => {
    if (!live) return
    let cancelled = false
    const tick = async () => {
      if (cancelled) return
      await liveRef.current(randomPose(), false)
      if (!cancelled) window.setTimeout(tick, 1200)
    }
    void tick()
    return () => { cancelled = true }
  }, [live])

  const autoStarted = useRef(false)
  useEffect(() => {
    if (!state || autoStarted.current) return
    const params = new URLSearchParams(window.location.search)
    if (params.has('fixed')) setFixedCamera(true)
    const auto = Number(params.get('auto') ?? 0)
    if (auto > 0) {
      autoStarted.current = true
      setQueue(auto)
    }
  }, [state])

  if (!state) {
    return <div className="loading-screen">Ожидание состояния двойника…</div>
  }

  return (
    <div className="capture">
      <header className="capture-head">
        <div>
          <div className="capture-title">Генератор синтетического датасета</div>
          <div className="capture-sub">
            кадр «камеры» рендерится из той же 3D-сцены, разметка считается по мировым координатам
          </div>
        </div>
        <div className="capture-stats">
          <span>кадров: <b>{stats?.images ?? 0}</b></span>
          <span>объектов: <b>{stats?.instances ?? 0}</b></span>
          {Object.entries(stats?.per_class ?? {}).map(([name, value]) => (
            <span key={name}>{name}: <b>{value}</b></span>
          ))}
        </div>
      </header>

      <div className="capture-body">
        <div className="capture-stage">
          <Canvas
            shadows
            dpr={1}
            gl={{ preserveDrawingBuffer: true, antialias: true }}
            camera={{ position: [60, 30, 60], fov: 40 }}
          >
            <SceneContent state={state} pose={pose} register={register} onReady={handleReady} />
          </Canvas>

          <div className="capture-controls">
            <button type="button" disabled={busy || queue > 0}
              onClick={() => void captureAt(randomPose())}>
              Снять кадр
            </button>
            <button type="button" disabled={busy || queue > 0} onClick={() => setQueue(20)}>
              +20 кадров
            </button>
            <button type="button" disabled={busy || queue > 0} onClick={() => setQueue(100)}>
              +100 кадров
            </button>
            <label className="capture-toggle">
              <input type="checkbox" checked={useCv} onChange={(e) => setUseCv(e.target.checked)} />
              проверять детектором
            </label>
            <label className="capture-toggle">
              <input type="checkbox" checked={fixedCamera}
                onChange={(e) => setFixedCamera(e.target.checked)} />
              фиксированная камера
            </label>
            <label className="capture-toggle">
              <input type="checkbox" checked={live}
                onChange={(e) => { setLive(e.target.checked); if (e.target.checked) setFixedCamera(true) }} />
              живой режим
            </label>
            <span className="capture-hint">
              {queue > 0 ? `в очереди: ${queue}` : busy ? 'рендер…' : 'готово'}
            </span>
          </div>
        </div>

        <aside className="capture-side">
          <div className="capture-preview">
            {shot ? (
              <>
                <img src={shot.url} alt="синтетический кадр" />
                {shot.labels.map((label, index) => (
                  <div
                    key={`gt-${index}`}
                    className="box"
                    style={{
                      left: `${(label.cx - label.w / 2) * 100}%`,
                      top: `${(label.cy - label.h / 2) * 100}%`,
                      width: `${label.w * 100}%`,
                      height: `${label.h * 100}%`,
                    }}
                  />
                ))}
                {detections.map((detection, index) => {
                  const [x0, y0, x1, y1] = detection.bbox
                  return (
                    <div
                      key={`cv-${index}`}
                      className="box box-cv"
                      style={{
                        left: `${(x0 / shot.width) * 100}%`,
                        top: `${(y0 / shot.height) * 100}%`,
                        width: `${((x1 - x0) / shot.width) * 100}%`,
                        height: `${((y1 - y0) / shot.height) * 100}%`,
                      }}
                      title={`${detection.name} ${detection.conf}`}
                    />
                  )
                })}
              </>
            ) : (
              <div className="capture-empty">Нажми «Снять кадр»</div>
            )}
          </div>

          <div className="capture-log">
            {log.length === 0 ? <div className="capture-muted">Лог пуст</div> : null}
            {log.map((line, index) => (
              <div key={index} className="capture-logline">{line}</div>
            ))}
          </div>

          <div className="capture-muted">
            Голубые рамки — эталонная разметка, зелёные — ответ детектора.
            Ракурс: {pose.preset}, fov {pose.fov.toFixed(0)}°, высота {pose.position[1].toFixed(0)} м.
          </div>
        </aside>
      </div>
    </div>
  )
}
