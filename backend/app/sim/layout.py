"""Геометрия площадки.

Координаты общие для бекенда и 3D-сцены: x — вдоль фасада склада,
z — от склада во двор (z растёт к дороге), y — вверх (только во фронтенде).
"""
from __future__ import annotations

# Склад
WAREHOUSE_X = (-30.0, 30.0)
WAREHOUSE_Z = (0.0, 18.0)
WAREHOUSE_HEIGHT = 9.0

# Доки на фасаде (z = 18), ворота смотрят во двор
DOCK_Z = 18.0
# Шесть ворот по фасаду — как на фото объекта
DOCK_XS = [-25.0, -15.0, -5.0, 5.0, 15.0, 25.0]

# Двор и дорога
YARD_Z = (18.0, 30.0)
ROAD_Z = 36.0
GATE_X = -2.0
TRUCK_PARK_OFFSET_Z = 6.5  # насколько грузовик отъезжает от стены, вставая под погрузку

# Стеллажи внутри склада (ряды вдоль x)
RACK_ROWS = 5
RACK_ROW_Z0 = 3.0
RACK_ROW_STEP = 2.6
RACK_BAYS = 9
RACK_BAY_STEP = 5.6
RACK_X0 = -24.0
RACK_HEIGHT = 6.0

# Забор и деревья
FENCE_Z = 31.0
TREE_Z = 33.0


def dock_position(index: int) -> tuple[float, float]:
    return DOCK_XS[index % len(DOCK_XS)], DOCK_Z


def truck_dock_position(dock_x: float) -> tuple[float, float]:
    """Грузовик стоит кормой к воротам: чуть дальше дока во двор."""
    return dock_x, DOCK_Z + TRUCK_PARK_OFFSET_Z


def rack_slots() -> list[tuple[float, float]]:
    """Позиции палет на полу склада (условные адреса хранения)."""
    slots: list[tuple[float, float]] = []
    for row in range(RACK_ROWS):
        z = RACK_ROW_Z0 + row * RACK_ROW_STEP
        for bay in range(RACK_BAYS):
            x = RACK_X0 + bay * RACK_BAY_STEP
            slots.append((round(x, 2), round(z, 2)))
    return slots


def layout_payload() -> dict:
    """Статичная геометрия для фронтенда."""
    return {
        "warehouse": {
            "x": list(WAREHOUSE_X),
            "z": list(WAREHOUSE_Z),
            "height": WAREHOUSE_HEIGHT,
        },
        "docks": [{"code": f"Bay {i + 1}", "x": x, "z": z} for i, (x, z) in enumerate(
            (dock_position(i) for i in range(len(DOCK_XS)))
        )],
        "road": {"z": ROAD_Z},
        "gate": {"x": GATE_X},
        "racks": {
            "rows": RACK_ROWS,
            "rowZ0": RACK_ROW_Z0,
            "rowStep": RACK_ROW_STEP,
            "bays": RACK_BAYS,
            "bayStep": RACK_BAY_STEP,
            "x0": RACK_X0,
            "height": RACK_HEIGHT,
        },
        "fence": {"z": FENCE_Z},
        "trees": {"z": TREE_Z, "xs": [-28, -22, -16, -10, 10, 16, 22, 28]},
    }
