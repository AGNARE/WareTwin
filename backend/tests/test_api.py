"""Тесты HTTP-слоя."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_health_and_root():
    with TestClient(app) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        assert client.get("/").json()["service"] == "WareTwin"


def test_sites_and_state():
    with TestClient(app) as client:
        sites = client.get("/api/sites").json()
        assert len(sites) == 3
        assert {s["code"] for s in sites} == {"SL-01", "WH-03", "WH-05"}

        state = client.get("/api/state", params={"site": "WH-03"}).json()
        assert state["site"]["code"] == "WH-03"
        assert state["layout"]["docks"]
        assert isinstance(state["trucks"], list)


def test_websocket_sends_snapshot():
    with TestClient(app) as client:
        with client.websocket_connect("/ws") as ws:
            message = ws.receive_json()
            assert message["type"] == "init"
            assert "SL-01" in message["states"]


def test_alerts_endpoint():
    """Оповещения отдают структуру и срабатывают на «молчащую камеру»."""
    with TestClient(app) as client:
        data = client.get("/api/alerts", params={"site": "SL-01"}).json()
        assert "items" in data and "counts" in data
        assert isinstance(data["items"], list)
        assert data["counts"]["warn"] >= 0

        kinds = {item["kind"] for item in data["items"]}
        assert "cv_silent" in kinds, "в тестах камера не пишет — должно сработать правило"

        for item in data["items"]:
            assert item["severity"] in ("warn", "info")
            assert item["page"] in ("shipments", "inventory", "inbound", "sites", "cameras")

def test_action_accept_inbound():
    """Приёмку можно подтвердить вручную; неизвестный код — 404."""
    with TestClient(app) as client:
        missing = client.post("/api/actions/accept-inbound",
                              json={"site": "SL-01", "code": "#IN-0000"})
        assert missing.status_code == 404

        rows = client.get("/api/inbound", params={"site": "SL-01"}).json()["items"]
        target = next((row for row in rows if row["status"] != "done"), None)
        if target is not None:
            done = client.post("/api/actions/accept-inbound",
                               json={"site": "SL-01", "code": target["code"]})
            assert done.status_code == 200
            assert done.json()["ok"] is True


def test_action_reassign_dock_unknown_truck():
    with TestClient(app) as client:
        response = client.post("/api/actions/reassign-dock",
                               json={"site": "SL-01", "truck": "TRK-0000"})
        assert response.status_code == 404

def test_shipment_detail_card():
    """Карточка отправки отдаёт машину, паллеты и историю."""
    with TestClient(app) as client:
        rows = client.get("/api/shipments", params={"site": "SL-01", "limit": 1}).json()
        assert rows, "нет отправок для проверки"
        code = rows[0]["code"].lstrip("#")

        detail = client.get(f"/api/shipments/{code}")
        assert detail.status_code == 200
        body = detail.json()
        assert body["code"].startswith("#")
        assert "events" in body and isinstance(body["events"], list)
        assert "pallets" in body and isinstance(body["pallets"], list)
        assert body["pallets_count"] >= 1

        missing = client.get("/api/shipments/SHP-00000")
        assert missing.status_code == 404

def test_export_csv():
    """Все выгрузки отдают CSV с BOM и точкой с запятой (для Excel)."""
    with TestClient(app) as client:
        for kind in ("shipments", "inventory", "events", "kpi", "inbound"):
            response = client.get(f"/api/export/{kind}", params={"site": "SL-01"})
            assert response.status_code == 200, kind
            assert "text/csv" in response.headers["content-type"]
            assert response.text.startswith("\ufeff"), kind
            assert ";" in response.text, kind