/** Случайные ракурсы «камеры наблюдения» для синтетического датасета. */

export type Preset = 'day' | 'overcast' | 'dusk'

export type Pose = {
  position: [number, number, number]
  target: [number, number, number]
  fov: number
  preset: Preset
}

const rand = (min: number, max: number) => min + Math.random() * (max - min)
const deg = (value: number) => (value * Math.PI) / 180

/**
 * Ракурс ограничен правдоподобными CCTV-видами: камера висит на высоте
 * от 8 до 30 м, смотрит на двор и фасад склада под углом 18–50°.
 * Слишком низкие или близкие ракурсы дают бесполезные кадры — их не генерируем.
 */
export function randomPose(): Pose {
  const target: [number, number, number] = [
    rand(-14, 14),
    rand(0, 2),
    rand(8, 22),
  ]

  const distance = rand(52, 105)
  const elevation = deg(rand(18, 48))
  const height = Math.max(8, Math.min(34, target[1] + Math.tan(elevation) * distance))

  // азимут: камера стоит во дворе (z > target.z) и немного сбоку
  const azimuth = deg(rand(-72, 72))
  const horizontal = Math.max(20, distance * Math.cos(elevation))

  const presets: Preset[] = ['day', 'day', 'overcast', 'dusk']

  return {
    position: [
      target[0] + Math.sin(azimuth) * horizontal,
      height,
      target[2] + Math.cos(azimuth) * horizontal,
    ],
    target,
    fov: rand(30, 55),
    preset: presets[Math.floor(Math.random() * presets.length)],
  }
}

export const LIGHT: Record<Preset, { bg: string; ambient: number; sun: number; sunColor: string }> = {
  day: { bg: '#e9eff7', ambient: 1.55, sun: 1.9, sunColor: '#ffffff' },
  overcast: { bg: '#dfe5ee', ambient: 2.1, sun: 0.9, sunColor: '#e2e8f0' },
  dusk: { bg: '#b9c3d6', ambient: 1.1, sun: 0.75, sunColor: '#f0c58a' },
}
