import { OrbitControls } from '@react-three/drei'
import { Canvas, useThree } from '@react-three/fiber'
import { useEffect } from 'react'
import * as THREE from 'three'
import type { TwinState } from '../api'
import { Ground, Racks, SiteFence, Warehouse } from './Environment'
import { Forklift, PalletStack, Truck } from './Vehicles'

/**
 * Ортографическая камера: zoom = «пикселей на метр».
 * Считаем его от ширины окна, чтобы на 1440px и на 2560px сцена
 * занимала примерно одинаковую долю экрана.
 */
function CameraRig() {
  const { camera, size } = useThree()

  useEffect(() => {
    const cam = camera as THREE.OrthographicCamera
    cam.zoom = Math.min(16.5, Math.max(9, size.width / 122))
    cam.updateProjectionMatrix()
  }, [camera, size.width])

  return null
}

export function Scene({ state }: { state: TwinState }) {
  const { layout, docks, trucks, forklifts, pallets } = state

  return (
    <Canvas
      shadows="soft"
      flat
      orthographic
      dpr={[1, 2]}
      camera={{ position: [86, 74, 96], zoom: 12.6, near: 0.1, far: 900 }}
      gl={{ antialias: true }}
    >
      <color attach="background" args={['#e9eff7']} />

      <ambientLight intensity={1.6} />
      <hemisphereLight args={['#ffffff', '#cbd5e1', 0.9]} />
      <directionalLight
        position={[38, 82, 26]}
        intensity={1.9}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-radius={3}
        shadow-camera-left={-85}
        shadow-camera-right={85}
        shadow-camera-top={85}
        shadow-camera-bottom={-85}
        shadow-bias={-0.0006}
      />

      <CameraRig />

      <Ground layout={layout} />
      <Warehouse layout={layout} docks={docks} />
      <Racks layout={layout} />
      <SiteFence layout={layout} />

      {pallets.map((p) => (
        <PalletStack key={p.code} pallet={p} />
      ))}
      {forklifts.map((f) => (
        <Forklift key={f.code} forklift={f} />
      ))}
      {trucks.map((t) => (
        <Truck key={t.code} truck={t} />
      ))}

      <OrbitControls
        target={[-4, 0, 15]}
        enablePan={false}
        minPolarAngle={0.35}
        maxPolarAngle={1.16}
        minZoom={6}
        maxZoom={26}
        enableDamping
        dampingFactor={0.08}
      />
    </Canvas>
  )
}
