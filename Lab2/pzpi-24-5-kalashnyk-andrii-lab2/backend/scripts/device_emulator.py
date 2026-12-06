"""Емулятор вимірювального вузла ESP32: періодично надсилає показання на сервер по HTTP.

Приклади (з папки backend):
  python -m scripts.device_emulator --key <ключ> --once
  python -m scripts.device_emulator --key <ключ> --interval 10
  python -m scripts.device_emulator --key <ключ> --leak --once
  python -m scripts.device_emulator --key <ключ> --interval 5 --offline 3

Алгоритм роботи вузла:
  1) отримати конфігурацію (GET /api/device/config);
  2) виміряти сирі значення;
  3) застосувати калібрування: значення = slope * raw + offset;
  4) надіслати пакет (POST /api/device/measurements); якщо зв'язку немає — накопичити в буфері.
"""
import argparse
import math
import random
import sys
import time
from datetime import datetime, timezone

import httpx

FIRMWARE_VERSION = "emu-1.0.0"
MAX_BUFFER = 500  # стільки показань сервер приймає за один запит


class Sensors:
    """Імітація датчиків: «справжні» значення води та похибки сенсорів."""

    def __init__(self, leak: bool) -> None:
        self.leak = leak
        self.started = time.time()

    def read_raw(self) -> dict[str, float]:
        """Повертає сирі показання: датчик температури занижує на 0.3 °C, датчик pH завищує на ~0.15."""
        t = time.time() - self.started
        true_temp = 25.5 + 0.4 * math.sin(t / 600) + random.gauss(0, 0.05)
        true_ph = 7.0 + 0.05 * math.sin(t / 900) + random.gauss(0, 0.01)
        return {
            "temperature": true_temp - 0.3,
            "ph": true_ph * 1.01 + 0.08,
            "level": 96.0 + random.gauss(0, 0.3),
            "leak": 1.0 if self.leak else 0.0,
        }


def get_config(client: httpx.Client) -> dict:
    """Завантажує конфігурацію вузла з сервера."""
    response = client.get("/api/device/config")
    response.raise_for_status()
    return response.json()


def calibrate(metric: str, raw: float, config: dict) -> float:
    """Застосовує коефіцієнти останнього калібрування (якщо воно є)."""
    coeffs = config.get("calibrations", {}).get(metric)
    if not coeffs:
        return raw
    return coeffs["slope"] * raw + coeffs["offset"]


def measure(sensors: Sensors, config: dict) -> list[dict]:
    """Робить один цикл вимірювань і повертає показання у форматі протоколу."""
    measured_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    readings = []
    for metric, raw in sensors.read_raw().items():
        reading = {"metric": metric, "value": round(calibrate(metric, raw, config), 3), "measured_at": measured_at}
        if metric in ("temperature", "ph"):
            reading["raw_value"] = round(raw, 3)  # архів сирих показників
        readings.append(reading)
    return readings


def send(client: httpx.Client, readings: list[dict]) -> dict:
    """Надсилає пакет показань і повертає відповідь сервера."""
    response = client.post(
        "/api/device/measurements", json={"firmware_version": FIRMWARE_VERSION, "readings": readings}
    )
    response.raise_for_status()
    return response.json()


def describe(readings: list[dict]) -> str:
    """Короткий опис показань для консолі."""
    return ", ".join(f"{r['metric']}={r['value']}" + (f" (raw {r['raw_value']})" if "raw_value" in r else "") for r in readings)


def main() -> None:
    """Розбирає параметри командного рядка і запускає цикл вимірювань."""
    parser = argparse.ArgumentParser(description="Емулятор вузла AquaStar (ESP32)")
    parser.add_argument("--key", required=True, help="Ключ вузла (X-Device-Key)")
    parser.add_argument("--url", default="http://localhost:8000", help="Адреса сервера")
    parser.add_argument("--interval", type=int, default=None, help="Період, с (за замовчуванням — з конфігурації сервера)")
    parser.add_argument("--once", action="store_true", help="Один цикл і вихід")
    parser.add_argument("--leak", action="store_true", help="Імітувати протікання (leak = 1)")
    parser.add_argument("--offline", type=int, default=0, metavar="N",
                        help="Перші N циклів «без зв'язку»: показання копляться в буфері, потім ідуть одним пакетом")
    args = parser.parse_args()

    sensors = Sensors(leak=args.leak)
    buffer: list[dict] = []
    cycle = 0
    with httpx.Client(base_url=args.url, headers={"X-Device-Key": args.key}, timeout=10) as client:
        try:
            config = get_config(client)
        except httpx.HTTPStatusError as exc:
            sys.exit(f"Сервер відхилив ключ: {exc.response.status_code} {exc.response.text}")
        except httpx.HTTPError as exc:
            sys.exit(f"Сервер недоступний: {exc}")
        interval = args.interval or config["interval_s"]
        print(f"Вузол {config['device_id']}, акваріум {config['aquarium_id']}, період {interval} с")
        print(f"Калібрування: {config['calibrations']}")

        while True:
            cycle += 1
            readings = measure(sensors, config)
            buffer = (buffer + readings)[-MAX_BUFFER:]
            if cycle <= args.offline:
                print(f"[{cycle}] немає зв'язку, у буфері {len(buffer)} показань: {describe(readings)}")
            else:
                try:
                    result = send(client, buffer)
                    print(f"[{cycle}] надіслано {len(buffer)}: {describe(readings)} -> {result}")
                    buffer = []
                    config = get_config(client)  # підхоплюємо нові межі та калібрування
                except httpx.HTTPError as exc:
                    print(f"[{cycle}] помилка надсилання ({exc}), у буфері {len(buffer)} показань")
            if args.once and cycle > args.offline:
                break
            time.sleep(interval)


if __name__ == "__main__":
    main()
