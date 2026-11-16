import { useEffect, useRef, useState } from 'react'
import { API_BASE, WS_URL, type TwinState } from './api'

/** Подписка на состояние двойника: WebSocket + начальная загрузка по HTTP. */
export function useTwin() {
  const [states, setStates] = useState<Record<string, TwinState>>({})
  const [connected, setConnected] = useState(false)
  const timer = useRef<number | undefined>(undefined)

  useEffect(() => {
    let alive = true
    let ws: WebSocket | null = null

    const connect = () => {
      if (!alive) return
      ws = new WebSocket(WS_URL)
      ws.onopen = () => setConnected(true)
      ws.onmessage = (event) => {
        try {
          const data = JSON.parse(event.data as string) as { states?: Record<string, TwinState> }
          if (data?.states) setStates(data.states)
        } catch {
          /* битый кадр игнорируем */
        }
      }
      ws.onclose = () => {
        setConnected(false)
        if (alive) timer.current = window.setTimeout(connect, 2000)
      }
    }

    connect()

    fetch(`${API_BASE}/api/state`)
      .then((r) => r.json() as Promise<TwinState>)
      .then((s) => {
        setStates((prev) => (Object.keys(prev).length ? prev : { [s.site.code]: s }))
      })
      .catch(() => undefined)

    return () => {
      alive = false
      window.clearTimeout(timer.current)
      ws?.close()
    }
  }, [])

  return { states, connected }
}
