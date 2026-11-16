"""Проверка WebSocket-канала: два тика подряд."""
from __future__ import annotations

import json

from websockets.sync.client import connect


def main() -> None:
    with connect("ws://127.0.0.1:8077/ws") as ws:
        for _ in range(2):
            msg = json.loads(ws.recv(timeout=5))
            states = msg["states"]
            first = next(iter(states.values()))
            print(msg["type"], "| sites:", list(states), "| clock:", first["clock"]["time"],
                  "| trucks:", len(first["trucks"]), "| dock statuses:",
                  [d["status"] for d in first["docks"]])


if __name__ == "__main__":
    main()
