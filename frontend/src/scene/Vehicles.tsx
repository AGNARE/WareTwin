import { useRef } from 'react'
import { Html } from '@react-three/drei'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import type { Forklift as ForkliftData, Pallet, Truck as TruckData } from '../api'

const v = (x: number, y: number, z: number): [number, number, number] => [x, y, z]

const CARRIER_COLOR: Record<string, string> = {
  CargoVista: '#ef8b3c',
  Bluepeak: '#2f6fed',
  Nordline: '#7c8aa0',
  WareTrack: '#12a594',
}

const STATUS_RU: Record<string, string> = {
  en_route: 'В пути',
  at_gate: 'На КПП',
  docking: 'У дока',
  loading: 'Погрузка',
  departed: 'Выехал',
}

function useDampTo(
  ref: React.RefObject<THREE.Group>,
  x: number,
  z: number,
  rotY: number,
  immediate = false,
) {
  useFrame((_, dt) => {
    const g = ref.current
    if (!g) return
    const step = Math.min(dt, 0.1)
    // если объект «телепортировался» (новый док, новая площадка) — не тянем его через всю сцену
    if (immediate || Math.hypot(g.position.x - x, g.position.z - z) > 35) {
      g.position.x = x
      g.position.z = z
      return
    }
    g.position.x = THREE.MathUtils.damp(g.position.x, x, 5, step)
    g.position.z = THREE.MathUtils.damp(g.position.z, z, 5, step)
    let delta = rotY - g.rotation.y
    delta = Math.atan2(Math.sin(delta), Math.cos(delta))
    g.rotation.y += delta * Math.min(1, step * 6)
  })
}

export function Truck({ truck, immediate = false }: { truck: TruckData; immediate?: boolean }) {
  const ref = useRef<THREE.Group>(null)
  const rotY =
    truck.status === 'en_route' ? -Math.PI / 2
      : truck.status === 'departed' ? Math.PI / 2
        : 0

  useDampTo(ref, truck.x, truck.z, rotY, immediate)
  const accent = CARRIER_COLOR[truck.carrier] ?? '#2f6fed'

  return (
    <group ref={ref} position={v(truck.x, 0, truck.z)} scale={1.15} userData={{ label: 'truck' }}>
      {/* прицеп */}
      <mesh position={v(0, 2.0, 1.3)} castShadow>
        <boxGeometry args={[2.45, 2.5, 5.1]} />
        <meshStandardMaterial color="#ffffff" />
      </mesh>
      <mesh position={v(0, 1.05, 1.3)} castShadow>
        <boxGeometry args={[2.5, 0.35, 5.15]} />
        <meshStandardMaterial color={accent} />
      </mesh>
      <mesh position={v(1.24, 2.0, 1.3)}>
        <boxGeometry args={[0.02, 1.2, 4.2]} />
        <meshStandardMaterial color={accent} />
      </mesh>

      {/* кабина */}
      <mesh position={v(0, 1.5, -2.3)} castShadow>
        <boxGeometry args={[2.35, 2.0, 2.0]} />
        <meshStandardMaterial color={accent} />
      </mesh>
      <mesh position={v(0, 2.0, -3.31)}>
        <boxGeometry args={[2.1, 0.75, 0.06]} />
        <meshStandardMaterial color="#dbeafe" />
      </mesh>

      {/* колёса */}
      {[-1.15, 1.15].flatMap((sx) =>
        [-2.35, 1.6, 2.9].map((z) => (
          <mesh key={`${sx}-${z}`} position={v(sx, 0.46, z)} rotation={[0, 0, Math.PI / 2]} castShadow>
            <cylinderGeometry args={[0.46, 0.46, 0.3, 14]} />
            <meshStandardMaterial color="#24303f" />
          </mesh>
        )),
      )}

      {truck.status !== 'departed' && (
        <Html position={v(0, 4.6, 0)} center className="truck-label">
          <b>{truck.code}</b> <span>{STATUS_RU[truck.status] ?? truck.status}</span>
        </Html>
      )}
    </group>
  )
}

export function Forklift({ forklift, immediate = false }: { forklift: ForkliftData; immediate?: boolean }) {
  const ref = useRef<THREE.Group>(null)
  useDampTo(ref, forklift.x, forklift.z, (forklift.heading * Math.PI) / 180, immediate)

  return (
    <group ref={ref} position={v(forklift.x, 0, forklift.z)} scale={0.95} userData={{ label: 'forklift' }}>
      <mesh position={v(0, 0.62, 0)} castShadow>
        <boxGeometry args={[1.35, 0.8, 1.9]} />
        <meshStandardMaterial color="#f4b41a" />
      </mesh>
      <mesh position={v(0, 1.5, 0.1)} castShadow>
        <boxGeometry args={[1.2, 0.12, 1.3]} />
        <meshStandardMaterial color="#26303d" />
      </mesh>
      {[[-0.55, -0.5], [0.55, -0.5], [-0.55, 0.7], [0.55, 0.7]].map(([x, z]) => (
        <mesh key={`${x}-${z}`} position={v(x, 1.1, z)}>
          <boxGeometry args={[0.09, 1.0, 0.09]} />
          <meshStandardMaterial color="#3b4654" />
        </mesh>
      ))}
      <mesh position={v(0, 1.25, -1.05)}>
        <boxGeometry args={[0.14, 2.1, 0.14]} />
        <meshStandardMaterial color="#3b4654" />
      </mesh>
      <mesh position={v(0, 0.3, -1.45)}>
        <boxGeometry args={[0.95, 0.1, 1.1]} />
        <meshStandardMaterial color="#54626f" />
      </mesh>
      {[[-0.62, -0.6], [0.62, -0.6], [-0.62, 0.55], [0.62, 0.55]].map(([x, z]) => (
        <mesh key={`w${x}-${z}`} position={v(x, 0.3, z)} rotation={[0, 0, Math.PI / 2]}>
          <cylinderGeometry args={[0.3, 0.3, 0.22, 12]} />
          <meshStandardMaterial color="#1f2733" />
        </mesh>
      ))}
    </group>
  )
}

export function PalletStack({ pallet }: { pallet: Pallet }) {
  return (
    <group position={v(pallet.x, 0, pallet.z)} userData={{ label: 'pallet' }}>
      <mesh position={v(0, 0.12, 0)} castShadow>
        <boxGeometry args={[1.35, 0.24, 1.35]} />
        <meshStandardMaterial color="#c08a53" />
      </mesh>
      <mesh position={v(0, 0.62, 0)} castShadow>
        <boxGeometry args={[1.2, 0.78, 1.2]} />
        <meshStandardMaterial color="#d9a869" />
      </mesh>
    </group>
  )
}
