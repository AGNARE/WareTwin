# WareTwin — Real-Time Warehouse Digital Twin

WareTwin is a full-stack prototype that visualizes simulated warehouse logistics in an interactive 3D control room. It explores how event-driven data and real-time updates can make warehouse activity easier to monitor and understand.

### Key features
- Simulated truck arrivals, loading docks, forklifts and pallet movements.
- Backend-driven warehouse state with real-time WebSocket updates and HTTP fallback.
- Interactive 3D visualization, event history and operational indicators.
- Experimental computer-vision pipeline for synthetic data and detection-to-event processing.
- Automated tests for simulation, API, WebSocket and other backend components.

### Technology stack
| Layer | Technologies |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic 2 |
| Database | SQLite (development), PostgreSQL |
| Frontend | React 18, TypeScript, Vite |
| 3D visualization | Three.js, React Three Fiber, drei |
| Real-time | WebSocket, asyncio |
| Experimental computer vision | YOLO, synthetic datasets |

**Architecture:** Python simulation → FastAPI state and event API → WebSocket → React/Three.js visualization.

**Project status:** research and demonstration prototype based on simulated operations, not a deployed warehouse system.

---

## Detailed technical documentation (Russian)

# WareTwin — цифровой двойник склада

3D-диспетчерская склада: изометрическая сцена, которая живёт по данным бекенда.
Симулятор генерирует события (прибытие фуры, постановка под погрузку, движение
погрузчика, приёмка паллет), FastAPI превращает их в состояние, WebSocket
раздаёт снимок, React + Three.js просто рисует то, что пришло.

![WareTwin](docs/shot-final.png)

**Демонстрационный кейс:** площадка `SL-01 · Smart Logistic · Бишкек` — учебная
модель по открытым материалам. Планировка приблизительная, операционные данные
синтетические, сотрудничество с компанией не подтверждено. Сценарий показа:
[docs/DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md), модель площадки и допущения:
[docs/DEMO_SITE.md](docs/DEMO_SITE.md).

Документация: [пояснительная записка](docs/REPORT.md) · [продукт и ценность](docs/PRODUCT.md) · [модули и бизнес-идея](docs/MODULES.md) · [CV-модуль](docs/CV.md) · [API](docs/API.md) · [сценарий защиты](docs/ZASHITA.md) · [результаты QA](docs/QA.md)

## Зачем

Учебный проект по дисциплине «Методы проектирования информационных систем»
(КГТУ, направление 710400 «Программная инженерия»). Задача — не CRUD, а
информационная система с моделью предметной области, симуляцией процессов и
визуализацией состояния в реальном времени.

Логика проекта: **бекенд — единственный источник правды**, 3D-сцена — это
представление. Поэтому система одинаково работает с симулятором, с реальным WMS
и (в следующей итерации) с машинным зрением.

## Что уже работает

- **Симулятор склада**: дискретное время (1 тик = 1 модельная минута), 3 площадки,
  по 4 дока, парк грузовиков четырёх перевозчиков, погрузчики с зарядом батареи,
  паллеты и остатки по 8 SKU.
- **Полный цикл отправки**: `picked → loaded → in_transit → delivered`,
  расчёт «доставки в срок» по обещанному клиенту сроку.
- **KPI**: доставка в срок, грузовики на площадке, занятость доков, запас,
  отгрузки за день, приёмка, средний цикл погрузки.
- **3D-сцена**: изометрия, стеллажи, доки со статусными огнями, грузовики с
  подписями, погрузчики, паллеты, КПП, деревья; камера вращается и зумится.
- **UI**: переключение площадок, KPI-карточки, панель площадки, инвентарь,
  таблица доков, лента событий, карточка отправки с таймлайном.
- **Real-time**: WebSocket с авто-переподключением и HTTP-фолбэком.
- **Тесты**: 29 pytest-тестов — симулятор, API, WebSocket, геометрия CV, трекер и треки, приёмка, оповещения, действия, экспорт.

## Архитектура

```
┌──────────────┐   тик 1 c    ┌──────────────┐   WebSocket   ┌──────────────┐
│  Симулятор   │ ───────────► │   FastAPI    │ ────────────► │  React + 3D  │
│  (Python)    │   события    │  + SQLAlchemy│   снимок 1 c  │  Three.js    │
└──────────────┘              │  + SQLite/PG │               └──────────────┘
                              └──────────────┘
                                     ▲
                                     │  (следующий шаг)
                              ┌──────────────┐
                              │  CV-модуль   │  YOLO → события → тот же API
                              └──────────────┘
```

## Стек

| Слой | Технологии |
|---|---|
| Бекенд | Python 3.12, FastAPI, SQLAlchemy 2.0, Pydantic 2, SQLite (dev) / PostgreSQL |
| Реальное время | WebSocket, asyncio-цикл симуляции |
| Фронтенд | React 18, TypeScript, Vite, @react-three/fiber, drei, Three.js |
| Тесты | pytest, httpx / TestClient |

## Запуск

Самый быстрый способ — один скрипт (поднимает оба сервиса):

```powershell
powershell -ExecutionPolicy Bypass -File .\run.ps1
```

Дальше приложение: **http://localhost:5473**, API: http://127.0.0.1:8077/docs.

### По отдельности

Бекенд:

```bash
cd backend
pip install -r requirements.txt
python -m uvicorn app.main:app --reload --port 8077
```

- API: http://127.0.0.1:8077/api/state?site=WH-01
- Swagger: http://127.0.0.1:8077/docs
- WebSocket: ws://127.0.0.1:8077/ws

Переменные окружения: `WARETWIN_DB` (строка подключения), `WARETWIN_TICK_SECONDS`,
`WARETWIN_SIM_MINUTES`, `WARETWIN_SIM_START`.

Фронтенд:

```bash
cd frontend
npm install
npm run dev        # http://localhost:5473
```

Если бекенд на другом адресе — `VITE_API=http://host:port npm run dev`.

Сбросить демо (мир пересоздаётся, часы на 08:00):

```bash
curl -X POST http://127.0.0.1:8077/api/sim/reset
```

### Тесты

```bash
cd backend
python -m pytest -q
```

## Страницы платформы

Слева — навигация, каждая страница отвечает на свой вопрос:

| Страница | Адрес | Вопрос пользователя |
|---|---|---|
| **Обзор** | `/#overview` | что происходит на площадке сейчас |
| **Оповещения** | `/#alerts` | что требует внимания: сроки, дефицит, очередь, камера |
| **Площадки** | `/#sites` | где из трёх складов хуже и почему |
| **Отправки** | `/#shipments` | что едет, что доставлено, что рискует опоздать |
| **Приёмка** | `/#inbound` | что приходит, где разгружается, сколько едет цикл |
| **Товары** | `/#inventory` | остатки, точки заказа, дефицит |
| **Аналитика** | `/#analytics` | динамика KPI за сутки |
| **Журнал** | `/#events` | разбор инцидентов: фильтры по группам и поиск |
| **Камеры** | `/?capture=1&fixed=1` | что видит машинное зрение |

Почему так: «Обзор» и «Площадки» отвечают на разные вопросы (мой склад vs
сравнение складов), «Отправки» — бизнес-объекты, «Товары» — медленные данные,
«Камеры» — рабочий экран, а не настройка. Подробный разбор модулей, которые
бывают в WMS, и бизнес-идея — в [docs/MODULES.md](docs/MODULES.md).

## Машинное зрение

Ключевая идея: **датасет генерирует сам продукт**. 3D-сцена знает мировые
координаты объектов, поэтому разметка считается точно, без ручной работы.

### 1. Генерация кадров

Откройте **http://localhost:5473/?capture=1** — это режим «камеры наблюдения»:

- случайный правдоподобный ракурс (высота 8–34 м, угол 18–48°, fov 30–55°);
- три световых пресета: день / пасмурно / сумерки;
- авторазметка по реальным `Box3` объектов сцены, с проверкой окклюзии рейкастом;
- кадр и `.txt` в формате YOLO пишутся в `backend/dataset/`;
- чекбокс «проверять детектором» накладывает на кадр ответ обученной модели;
- чекбокс «фиксированная камера» (`?fixed=1`) держит ракурс — так работает
  реальное CCTV, и только в этом режиме осмыслен трекинг объектов.

Быстрый набор пачки кадров из консоли:

```bash
chrome --headless=new --virtual-time-budget=240000 \
  "http://localhost:5473/?capture=1&auto=400"
```

### 2. Подготовка и обучение

```bash
cd backend
python scripts/prepare_dataset.py           # train/val + data.yaml
python scripts/train_yolo.py --fast         # ~7 минут на CPU, для проверки
python scripts/train_yolo.py                # ~40 минут, метрики для отчёта
python scripts/eval_yolo.py                 # mAP по классам -> runs/metrics.json
```

Веса складываются в `backend/runs/waretwin-synth/weights/best.pt`.
Сервис подхватывает их сам (`WARETWIN_MODEL` — если путь другой).

Текущий результат на 135 отложенных кадрах: **mAP@0.5 = 0.861**, mAP@0.5:0.95 = 0.647.
По классам: truck 0.987, forklift 0.982, pallet 0.615 (паллеты мелкие и часто
перекрыты — это ограничение, а не баг). Подробнее — [docs/CV.md](docs/CV.md).

### 3. Инференс и события

```bash
python scripts/cv_check.py                  # детекции по кадру из датасета
```

`POST /api/cv/detect` принимает кадр и позу камеры, возвращает детекции,
сопоставляет их с зонами доков (проекция мировых полигонов в пиксели)
и пишет в журнал событие вида `CV: truck в зоне Bay 2 (0.87)` — то самое,
что видно в ленте событий дашборда.

Классы: `pallet`, `forklift`, `truck`.

## API

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/api/health` | проверка живости |
| GET | `/api/sites` | список площадок |
| GET | `/api/state?site=WH-01` | полный снимок состояния площадки |
| GET | `/api/events?site=WH-01&limit=20` | журнал событий |
| POST | `/api/sim/reset` | перезапуск демо |
| POST | `/api/dataset/frame` | сохранить синтетический кадр + разметку |
| GET | `/api/dataset/stats` | счётчики датасета |
| POST | `/api/dataset/reset` | очистить датасет |
| GET | `/api/cv/status` | загружены ли веса детектора |
| POST | `/api/cv/detect` | кадр → детекции → события |
| WS | `/ws` | `{type: init\|tick, states: {WH-01: …, WH-03: …}}` |

Снимок состояния — единый контракт между бекендом и 3D: `site`, `clock`, `kpi`,
`docks`, `trucks`, `forklifts`, `pallets`, `inventory`, `shipments`, `events`,
`layout`. Геометрия площадки тоже приходит с бекенда (`layout`), поэтому
фронтенд не знает координат — он рисует то, что ему отдали.

## Модель данных

`Site → Dock → Truck → Shipment → Pallet`, плюс `Sku → Inventory`,
`Forklift`, `EventLog`, `SimClock`.

Ключевое решение: **грузовик — физический объект, отправка — бизнес-объект**.
Машина уезжает и удаляется, а отправка продолжает жить в статусе `in_transit`
до расчёта факта доставки и `on_time`.

## Дальше по плану

1. **Трекинг с ID объектов**: ByteTrack поверх подтверждения по кадрам
   (подтверждение уже сделано — `app/cv/tracker.py`).
2. **Симулятор как отдельный сервис** (сейчас живёт в процессе API).
3. **PostgreSQL + Alembic**.
4. **Документация** — `docs/` (продукт, модель, API, отчёт).

## Структура

```
waretwin/
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI, WebSocket, цикл симуляции
│   │   ├── models.py        # модель данных
│   │   ├── db.py, config.py
│   │   ├── api/
│   │   │   ├── routes.py    # состояние, события, reset
│   │   │   ├── dataset.py   # приём синтетических кадров
│   │   │   └── cv.py        # детекции → зоны → события
│   │   ├── cv/
│   │   │   ├── detector.py  # ленивая загрузка YOLO
│   │   │   └── zones.py     # проекция зон доков в пиксели
│   │   └── sim/
│   │       ├── engine.py    # симуляция + снимок состояния
│   │       └── layout.py    # геометрия площадки (общая для API и 3D)
│   ├── scripts/             # smoke, ws_check, prepare_dataset, train_yolo, cv_check
│   ├── dataset/             # кадры + разметка (генерируются)
│   └── tests/
├── frontend/
│   └── src/
│       ├── scene/           # Environment, Vehicles, Scene
│       ├── capture/         # генератор датасета, авторазметка, позы камеры
│       ├── ui/Panels.tsx    # верхняя панель, KPI, панель площадки
│       ├── useTwin.ts       # WebSocket-подписка
│       └── api.ts           # типы контракта
├── docs/                    # PRODUCT.md, CV.md, скриншоты
└── run.ps1                  # запуск бекенда и фронтенда
```
