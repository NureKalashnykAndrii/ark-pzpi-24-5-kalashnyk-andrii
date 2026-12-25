"""Допоміжні функції тестів бізнес-логіки."""
from datetime import datetime, timedelta, timezone

BASE = datetime(2026, 12, 1, 10, 0, tzinfo=timezone.utc)


def at(minutes: float) -> str:
    """Час BASE + minutes у форматі ISO 8601."""
    return (BASE + timedelta(minutes=minutes)).isoformat()


def send(client, device: dict, *items: tuple[str, float, str]):
    """Надсилає показання (metric, value, measured_at) від вузла і повертає JSON відповіді."""
    body = {"readings": [{"metric": m, "value": v, "measured_at": t} for m, v, t in items]}
    response = client.post("/api/device/measurements", json=body, headers={"X-Device-Key": device["api_key"]})
    assert response.status_code == 200, response.text
    return response.json()


def series(metric: str, values: list[float], start: float = 0, step: float = 10) -> list[tuple[str, float, str]]:
    """Ряд показань одного параметра з кроком step хвилин."""
    return [(metric, v, at(start + i * step)) for i, v in enumerate(values)]
