# API WareTwin

Все эндпоинты отдают и принимают JSON. Базовый адрес по умолчанию —
`http://127.0.0.1:8077`. Интерактивная документация — `/docs` (Swagger).

## Состояние и события

### `GET /api/health`

```json
{"status": "ok"}
```

### `GET /api/sites`

Список площадок.

```json
[{"code": "WH-01", "name": "Riverside Hub", "kind": "distribution",
  "city": "Bishkek", "address": "12 Riverside Dr.", "capacity": 2400}]
```

### `GET /api/state?site=WH-01`

Полный снимок площадки — единый контракт между бекендом, 3D-сценой и UI.

| Поле | Содержимое |
|---|---|
| `site` | код, название, тип, адрес, вместимость |
| `clock` | модельное время: `minute`, `day`, `time` («14:05») |
| `kpi` | `on_time_pct`, `trucks_on_site`, `docks_used/total`, `stock_on_hand`, `capacity_pct`, `outbound_today`, `putaways_today`, `avg_dwell_min` |
| `docks[]` | `code`, `x`, `z`, `status` (`free\|docking\|loading`), `truck` |
| `trucks[]` | `code`, `carrier`, `status`, `x`, `z`, `heading`, `dock` |
| `forklifts[]` | `code`, `status`, `x`, `z`, `heading`, `battery` |
| `pallets[]` | `code`, `x`, `z`, `sku` (только лежащие на полу) |
| `inventory[]` | `code`, `name`, `qty`, `status` (`In stock\|Low stock`) |
| `shipments[]` | `code`, `status`, `counterparty`, `pallets`, `promised`, `planned`, `on_time` |
| `events[]` | последние 12: `time`, `type`, `message`, `severity` |
| `layout` | геометрия площадки: склад, доки, стеллажи, дорога, забор, деревья |

`layout` отдаётся бекендом намеренно: фронтенд не знает координат и просто
рисует то, что пришло. Поэтому сцена и данные не могут разъехаться.

### `GET /api/events?site=WH-01&limit=20`

Журнал событий площадки (последние сверху).

### `POST /api/sim/reset`

Пересоздаёт мир: часы на 08:00, чистые события, свежие отправки.
Нужен для демо и для тестов.

### `WS /ws`

При подключении приходит `{"type": "init", "states": {...}}`, дальше раз в
секунду — `{"type": "tick", "states": {"WH-01": {...}, "WH-03": {...}, "WH-05": {...}}}`.

## Датасет (синтетика)

### `POST /api/dataset/frame`

```json
{
  "image": "data:image/png;base64,...",
  "labels": [{"cls": 2, "cx": 0.41, "cy": 0.52, "w": 0.12, "h": 0.08}],
  "meta": {"site": "WH-01", "time": "09:14", "preset": "day",
           "pose": {"position": [..], "target": [..], "fov": 42},
           "size": {"width": 1116, "height": 819}}
}
```

Сохраняет кадр в `backend/dataset/images/frame_NNNNNN.png` и разметку
в `labels/frame_NNNNNN.txt` (формат YOLO: `cls cx cy w h`, нормализовано).
Строка метаданных дописывается в `dataset/meta.jsonl`.

### `GET /api/dataset/stats`

```json
{"images": 895, "instances": 3875,
 "per_class": {"pallet": 578, "forklift": 1351, "truck": 1946},
 "classes": ["pallet", "forklift", "truck"]}
```

### `POST /api/dataset/reset`

Удаляет кадры, разметку и метаданные.

## Машинное зрение

### `GET /api/cv/status`

```json
{"model": "...\\runs\\waretwin-synth\\weights\\best.pt", "ready": true}
```

`ready: false` — веса ещё не обучены; остальные эндпоинты при этом работают,
просто детекций будет ноль.

### `POST /api/cv/detect`

```json
{
  "image": "data:image/png;base64,...",
  "site": "WH-01",
  "pose": {"position": [14.9, 30.8, 100.9], "target": [8.8, 0.4, 19.4],
           "fov": 42.7, "width": 1116, "height": 819}
}
```

Ответ:

```json
{
  "detections": [{"cls": 2, "name": "truck", "conf": 0.91,
                  "bbox": [496.4, 495.8, 561.9, 582.6]}],
  "hits": [{"dock": "Bay 3", "name": "truck", "conf": 0.91, "confirmed": true}],
  "tracks": [{"id": 7, "name": "truck", "zone": "Bay 3", "dwell": 54.2, "hits": 12}],
  "events": [
    "CV: truck #7 вошёл в Bay 3",
    "CV: truck в зоне Bay 3 (0.91)"
  ]
}
```

`confirmed` — попадание пережило 3 кадра подряд. `tracks` — живые треки
площадки с ID, зоной и временем стоянки. События пишутся в `EventLog`
с типами `CV_DETECTION`, `CV_TRACK_ENTER`, `CV_TRACK_EXIT`, `CV_LONG_DWELL`.

Поза камеры необязательна: без неё вернутся только детекции, без зон.
С зонами работает так: мировые полигоны доков проецируются в пиксели кадра,
проверяется, попала ли нижняя точка рамки внутрь полигона.

События пишутся в общий `EventLog` с типом `CV_DETECTION` и попадают в ленту
дашборда. Антидребезг: одна и та же пара «объект + док» не чаще раза в 5
модельных минут.

## Коды ошибок

| Ситуация | Ответ |
|---|---|
| битый base64 или не `data:image/...` | `{"error": "ожидается data:image/... base64"}` |
| неизвестная площадка | пустой `hits`/`events`, детекции возвращаются |
| модель не обучена | `detections: []` (это не ошибка) |
