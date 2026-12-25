"""Проста перевірка навантаження: кілька користувачів одночасно читають дані через API. Нічого не змінює.

Запуск з папки backend (пароль - зі змінної AQUASTAR_PASSWORD або з клавіатури):
  python -m scripts.load_test --email demo@aquastar.local --users 20 --requests 1000
"""
import argparse
import asyncio
import getpass
import os
import statistics
import sys
import time

import httpx


def percentile(values: list[float], percent: float) -> float:
    """Значення, не більше за яке мають percent відсотків вимірів."""
    ordered = sorted(values)
    index = max(0, -(-len(ordered) * percent // 100) - 1)  # округлення вгору без math
    return ordered[int(index)]


def report(times: list[float], errors: int, elapsed: float) -> str:
    """Підсумок українською; times - тривалість кожного запиту в секундах."""
    return (
        f"Запитів: {len(times)}, помилок: {errors}\n"
        f"Медіана: {statistics.median(times) * 1000:.0f} мс, 95-й процентиль: {percentile(times, 95) * 1000:.0f} мс\n"
        f"Запитів за секунду: {len(times) / elapsed:.0f}"
    )


async def login(client: httpx.AsyncClient, email: str, password: str) -> None:
    """Вхід один раз: далі всі «користувачі» працюють з тим самим токеном."""
    response = await client.post("/api/auth/login", data={"username": email, "password": password})
    response.raise_for_status()
    client.headers["Authorization"] = f"Bearer {response.json()['access_token']}"


async def read_paths(client: httpx.AsyncClient) -> list[str]:
    """Адреси, які найчастіше відкривають клієнти."""
    aquariums = (await client.get("/api/aquariums")).raise_for_status().json()
    paths = ["/api/aquariums/overview", "/api/events?status=active", "/api/profiles"]
    for aquarium in aquariums[:3]:
        paths.append(f"/api/aquariums/{aquarium['id']}")
        paths.append(f"/api/aquariums/{aquarium['id']}/measurements?metric=temperature&limit=500")
    return paths


async def run(client: httpx.AsyncClient, users: int, requests: int) -> tuple[list[float], int, float]:
    """Виконує requests запитів силами users одночасних користувачів. Повертає (тривалості, помилки, загальний час)."""
    paths = await read_paths(client)
    queue = iter(range(requests))
    times: list[float] = []
    errors = 0

    async def user() -> None:
        nonlocal errors
        for number in queue:
            started = time.perf_counter()
            try:
                ok = (await client.get(paths[number % len(paths)])).status_code == 200
            except httpx.HTTPError:
                ok = False
            times.append(time.perf_counter() - started)
            errors += not ok

    started = time.perf_counter()
    await asyncio.gather(*(user() for _ in range(users)))
    return times, errors, time.perf_counter() - started


async def main() -> None:
    parser = argparse.ArgumentParser(description="Перевірка навантаження AquaStar (лише читання)")
    parser.add_argument("--url", default="http://localhost:8000", help="Адреса сервера")
    parser.add_argument("--email", required=True, help="Користувач, чиї дані читаються")
    parser.add_argument("--users", type=int, default=20, help="Скільки користувачів працює одночасно")
    parser.add_argument("--requests", type=int, default=1000, help="Скільки запитів виконати разом")
    parser.add_argument("--insecure", action="store_true", help="Не перевіряти сертифікат (самопідписаний HTTPS)")
    args = parser.parse_args()
    if args.users < 1 or args.requests < 1:
        parser.error("--users і --requests мають бути більшими за 0")
    password = os.environ.get("AQUASTAR_PASSWORD") or getpass.getpass("Пароль: ")

    limits = httpx.Limits(max_connections=args.users)
    async with httpx.AsyncClient(base_url=args.url, timeout=30, limits=limits, verify=not args.insecure) as client:
        try:
            await login(client, args.email, password)
            times, errors, elapsed = await run(client, args.users, args.requests)
        except httpx.HTTPError as exc:
            sys.exit(f"Не вдалося почати перевірку: {exc}")
    print(f"Користувачів одночасно: {args.users}")
    print(report(times, errors, elapsed))
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    asyncio.run(main())
