import { useMemo } from 'react'
import { Html } from '@react-three/drei'
import type { Dock, Layout } from '../api'

const v = (x: number, y: number, z: number): [number, number, number] => [x, y, z]

const DOCK_COLOR: Record<string, string> = {
  free: '#22c55e',
  docking: '#f59e0b',
  loading: '#3b82f6',
}

/** Пол, дорога, разметка. */
export function Ground({ layout }: { layout: Layout }) {
  const dashes = useMemo(
    () => Array.from({ length: 26 }, (_, i) => -80 + i * 6.2),
    [],
  )

  return (
    <group>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={v(0, -0.02, 22)} receiveShadow>
        <planeGeometry args={[200, 140]} />
        <meshStandardMaterial color="#e8eef7" />
      </mesh>

      {/* газон за забором */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={v(0, 0, layout.fence.z + 2.4)} receiveShadow>
        <planeGeometry args={[200, 5]} />
        <meshStandardMaterial color="#dcebdd" />
      </mesh>

      {/* дорога */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={v(0, 0.01, layout.road.z)} receiveShadow>
        <planeGeometry args={[200, 9]} />
        <meshStandardMaterial color="#d5dfec" />
      </mesh>
      {dashes.map((x) => (
        <mesh key={x} rotation={[-Math.PI / 2, 0, 0]} position={v(x, 0.02, layout.road.z)}>
          <planeGeometry args={[3, 0.28]} />
          <meshStandardMaterial color="#ffffff" />
        </mesh>
      ))}

      {/* площадка перед доками */}
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={v(0, 0.005, 23)} receiveShadow>
        <planeGeometry args={[74, 10]} />
        <meshStandardMaterial color="#eef3fa" />
      </mesh>
    </group>
  )
}

/** Здание склада, ворота и статусные огни доков. */
export function Warehouse({ layout, docks }: { layout: Layout; docks: Dock[] }) {
  const [x0, x1] = layout.warehouse.x
  const [z0, z1] = layout.warehouse.z
  const w = x1 - x0
  const d = z1 - z0
  const h = layout.warehouse.height
  const cx = (x0 + x1) / 2
  const cz = (z0 + z1) / 2
  const t = 0.5

  return (
    <group>
      {/* пол склада */}
      <mesh position={v(cx, 0.02, cz)} receiveShadow>
        <boxGeometry args={[w - 0.4, 0.06, d - 0.4]} />
        <meshStandardMaterial color="#dfe7f2" />
      </mesh>

      {/* стены без крыши: интерьер видно сверху, как в цифровом двойнике */}
      <mesh position={v(cx, h / 2, z0 + t / 2)} castShadow receiveShadow>
        <boxGeometry args={[w, h, t]} />
        <meshStandardMaterial color="#e3e6ea" />
      </mesh>
      <mesh position={v(x0 + t / 2, h / 2, cz)} castShadow receiveShadow>
        <boxGeometry args={[t, h, d]} />
        <meshStandardMaterial color="#d9dde3" />
      </mesh>
      <mesh position={v(x1 - t / 2, h / 2, cz)} castShadow receiveShadow>
        <boxGeometry args={[t, h, d]} />
        <meshStandardMaterial color="#d9dde3" />
      </mesh>

      {/* фасад: низкая стена с воротами — видно, что происходит внутри */}
      <mesh position={v(cx, 2.3, z1 - t / 2)} castShadow receiveShadow>
        <boxGeometry args={[w, 4.6, t]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
      <mesh position={v(cx, 4.75, z1 - t / 2)}>
        <boxGeometry args={[w, 0.3, t + 0.1]} />
        <meshStandardMaterial color="#2563eb" />
      </mesh>

      {/* кровля-«стекло» цифрового двойника */}
      <mesh position={v(cx, h + 0.1, cz)}>
        <boxGeometry args={[w + 0.3, 0.16, d + 0.3]} />
        <meshStandardMaterial
          color="#cfe0f5"
          transparent
          opacity={0.16}
          depthWrite={false}
          side={2}
        />
      </mesh>

      {/* офисный блок слева */}
      <mesh position={v(x0 - 6, 3.2, 6)} castShadow receiveShadow>
        <boxGeometry args={[12, 6.4, 12]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
      <mesh position={v(x0 - 6, 6.6, 6)}>
        <boxGeometry args={[12.4, 0.4, 12.4]} />
        <meshStandardMaterial color="#cfe0f5" />
      </mesh>
      {[2.2, 4.4].map((y) => (
        <mesh key={y} position={v(x0 - 0.02, y, 6)} rotation={[0, Math.PI / 2, 0]}>
          <planeGeometry args={[10, 1.2]} />
          <meshStandardMaterial color="#93c5fd" />
        </mesh>
      ))}

      {/* ворота + платформы + огни статуса */}
      {docks.map((dock) => (
        <group key={dock.code} position={v(dock.x, 0, dock.z)}>
          <mesh position={v(0, 2.0, 0.05)}>
            <boxGeometry args={[7, 4.0, 0.18]} />
            <meshStandardMaterial color="#1e293b" />
          </mesh>
          <mesh position={v(0, 0.25, 1.6)} castShadow receiveShadow>
            <boxGeometry args={[7.6, 0.5, 3]} />
            <meshStandardMaterial color="#e5ecf6" />
          </mesh>
          <mesh position={v(0, 0.55, 3.05)}>
            <boxGeometry args={[7.6, 0.14, 0.14]} />
            <meshStandardMaterial color="#facc15" />
          </mesh>
          <Html position={v(0, 6.1, 0.6)} center className="scene-label">
            {dock.code}
          </Html>
          <mesh position={v(0, 5.2, 0.35)}>
            <sphereGeometry args={[0.3, 16, 16]} />
            <meshStandardMaterial
              color={DOCK_COLOR[dock.status] ?? '#22c55e'}
              emissive={DOCK_COLOR[dock.status] ?? '#22c55e'}
              emissiveIntensity={0.6}
            />
          </mesh>
        </group>
      ))}

      <pointLight position={v(cx, 7.5, cz)} intensity={40} distance={45} color="#ffffff" />
    </group>
  )
}

/** Стеллажи: три яруса на ряд. */
export function Racks({ layout }: { layout: Layout }) {
  const { rows, rowZ0, rowStep, bays, bayStep, x0, height } = layout.racks
  const length = (bays - 1) * bayStep + 2.4
  const cx = x0 + length / 2 - 1.2
  const levels = [1.2, height / 2, height - 1.0]

  const items = useMemo(() => {
    const list: { x: number; y: number; z: number; len: number }[] = []
    for (let r = 0; r < rows; r += 1) {
      const z = rowZ0 + r * rowStep
      for (const y of levels) list.push({ x: cx, y, z, len: length })
    }
    return list
  }, [rows, rowZ0, rowStep, cx, length, levels.join(',')])

  return (
    <group>
      {items.map((it, i) => (
        <mesh key={i} position={v(it.x, it.y, it.z)} castShadow>
          <boxGeometry args={[it.len, 0.16, 1.5]} />
          <meshStandardMaterial color="#e8702a" />
        </mesh>
      ))}
      {Array.from({ length: rows }, (_, r) => {
        const z = rowZ0 + r * rowStep
        const posts = Array.from({ length: Math.floor((bays - 1) / 2) + 1 }, (_, i) => x0 + i * 2 * bayStep)
        return posts.map((px) =>
          [-0.7, 0.7].map((side) => (
            <mesh key={`${r}-${px}-${side}`} position={v(px, height / 2, z + side)} castShadow>
              <boxGeometry args={[0.2, height, 0.2]} />
              <meshStandardMaterial color="#b7c0c9" />
            </mesh>
          )),
        )
      })}
    </group>
  )
}

/** Забор, деревья, КПП. */
export function SiteFence({ layout }: { layout: Layout }) {
  const posts = useMemo(() => Array.from({ length: 21 }, (_, i) => -50 + i * 5), [])
  return (
    <group>
      <mesh position={v(0, 1.0, layout.fence.z)}>
        <boxGeometry args={[100, 0.12, 0.12]} />
        <meshStandardMaterial color="#b6c2d2" />
      </mesh>
      <mesh position={v(0, 0.55, layout.fence.z)}>
        <boxGeometry args={[100, 0.08, 0.08]} />
        <meshStandardMaterial color="#cfd8e3" />
      </mesh>
      {posts.map((x) => (
        <mesh key={x} position={v(x, 0.65, layout.fence.z)} castShadow>
          <boxGeometry args={[0.14, 1.3, 0.14]} />
          <meshStandardMaterial color="#a9b6c7" />
        </mesh>
      ))}

      {layout.trees.xs.map((x) => (
        <group key={x} position={v(x, 0, layout.trees.z)}>
          <mesh position={v(0, 0.6, 0)} castShadow>
            <cylinderGeometry args={[0.16, 0.2, 1.2, 8]} />
            <meshStandardMaterial color="#9b7653" />
          </mesh>
          <mesh position={v(0, 2.0, 0)} castShadow>
            <coneGeometry args={[1.05, 2.4, 8]} />
            <meshStandardMaterial color="#7fb47c" />
          </mesh>
          <mesh position={v(0, 3.0, 0)} castShadow>
            <coneGeometry args={[0.7, 1.5, 8]} />
            <meshStandardMaterial color="#8fc48c" />
          </mesh>
        </group>
      ))}

      <Html position={v(0, 3.2, 24)} center className="scene-zone">
        зона ожидания
      </Html>

      {/* КПП */}
      <group position={v(layout.gate.x, 0, layout.road.z - 3.2)}>
        <Html position={v(0, 4.4, 0)} center className="scene-zone">
          КПП
        </Html>
        <mesh position={v(0, 1.4, 0)} castShadow>
          <boxGeometry args={[3.4, 2.8, 2.4]} />
          <meshStandardMaterial color="#ffffff" />
        </mesh>
        <mesh position={v(0, 2.9, 0)}>
          <boxGeometry args={[3.8, 0.24, 2.8]} />
          <meshStandardMaterial color="#2563eb" />
        </mesh>
        <mesh position={v(0, 1.7, 1.22)}>
          <planeGeometry args={[2.4, 0.9]} />
          <meshStandardMaterial color="#bfdbfe" />
        </mesh>
      </group>
    </group>
  )
}
