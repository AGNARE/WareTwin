/**
 * Авторазметка: берём настоящие мировые bounding box'ы объектов сцены
 * (Box3.setFromObject) и проецируем их в пиксели. Никаких ручных констант —
 * рамка всегда совпадает с тем, что реально нарисовано.
 */
import * as THREE from 'three'

export type Label = { cls: number; cx: number; cy: number; w: number; h: number }

export const CLASSES = ['pallet', 'forklift', 'truck'] as const
const CLASS_ID: Record<string, number> = { pallet: 0, forklift: 1, truck: 2 }

const CORNER = new THREE.Vector3()
const BOX = new THREE.Box3()
const CENTER = new THREE.Vector3()
const RAY = new THREE.Raycaster()

function belongsTo(object: THREE.Object3D, ancestor: THREE.Object3D): boolean {
  let node: THREE.Object3D | null = object
  while (node) {
    if (node === ancestor) return true
    node = node.parent
  }
  return false
}

export function collectLabels(
  scene: THREE.Object3D,
  camera: THREE.PerspectiveCamera,
  width: number,
  height: number,
): Label[] {
  const labels: Label[] = []

  scene.updateMatrixWorld(true)
  camera.updateMatrixWorld(true)

  scene.traverse((object) => {
    const kind = (object.userData as { label?: string } | undefined)?.label
    if (!kind) return

    BOX.setFromObject(object)
    if (BOX.isEmpty()) return

    // окклюзия: если центр объекта перекрыт чем-то другим — не размечаем
    BOX.getCenter(CENTER)
    const direction = CENTER.clone().sub(camera.position)
    const distance = direction.length()
    RAY.set(camera.position, direction.normalize())
    RAY.near = 0
    RAY.far = Math.max(0.1, distance - 0.4)
    const hits = RAY.intersectObjects(scene.children, true)
    if (hits.length > 0 && !belongsTo(hits[0].object, object)) return

    let minX = Infinity
    let minY = Infinity
    let maxX = -Infinity
    let maxY = -Infinity

    for (let i = 0; i < 8; i += 1) {
      CORNER.set(
        i & 1 ? BOX.max.x : BOX.min.x,
        i & 2 ? BOX.max.y : BOX.min.y,
        i & 4 ? BOX.max.z : BOX.min.z,
      ).project(camera)

      if (CORNER.z < -1 || CORNER.z > 1) return // объект за камерой

      const px = (CORNER.x * 0.5 + 0.5) * width
      const py = (-CORNER.y * 0.5 + 0.5) * height
      minX = Math.min(minX, px)
      minY = Math.min(minY, py)
      maxX = Math.max(maxX, px)
      maxY = Math.max(maxY, py)
    }

    // объект, обрезанный краем кадра, для обучения бесполезен — пропускаем
    const margin = width * 0.02
    if (minX < -margin || minY < -margin || maxX > width + margin || maxY > height + margin) return

    const x0 = Math.max(0, minX)
    const y0 = Math.max(0, minY)
    const x1 = Math.min(width, maxX)
    const y1 = Math.min(height, maxY)

    if (x1 - x0 < 18 || y1 - y0 < 18) return // слишком мелко для обучения

    labels.push({
      cls: CLASS_ID[kind] ?? 0,
      cx: (x0 + x1) / 2 / width,
      cy: (y0 + y1) / 2 / height,
      w: (x1 - x0) / width,
      h: (y1 - y0) / height,
    })
  })

  return labels
}
