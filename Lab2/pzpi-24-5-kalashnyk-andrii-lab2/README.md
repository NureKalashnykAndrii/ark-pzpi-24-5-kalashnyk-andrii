# AquaStar — програмна система для моніторингу акваріумів

Серверна частина системи: база даних і REST API.

Система лише спостерігає і попереджає, нічим не керує. Вимірювальний вузол на ESP32 вимірює температуру, pH, рівень води і протікання та надсилає показання на сервер по HTTP. Сервер зберігає показання, профілі допустимих меж, журнал обслуговування і калібрування датчиків.

## Технології

Python 3.10, FastAPI, PostgreSQL 16 (Docker), SQLAlchemy 2, Alembic, Pydantic v2, JWT, bcrypt, pytest.

## Структура

```
docker-compose.yml        PostgreSQL 16: робоча БД aquastar і тестова aquastar_test
docker/postgres-init/     скрипт створення тестової БД
backend/
  app/
    models.py             ORM-моделі (10 таблиць)
    crud/                 функції роботи з БД
    routers/              ендпоінти REST API
    schemas/              Pydantic-схеми запитів і відповідей
    security.py, deps.py  паролі, JWT, ключі пристроїв, автентифікація
  alembic/                міграції схеми БД
  scripts/seed.py         тестові дані
  scripts/device_emulator.py  емулятор вимірювального вузла ESP32
  tests/                  автоматичні тести API та БД
```

## Запуск (Windows PowerShell)

Потрібні Docker Desktop і Python 3.10 або новіший. Команди виконуються з цієї папки.

```powershell
docker compose up -d                       # база даних
cd backend
py -3.10 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env                     # замініть JWT_SECRET на випадковий рядок
.\.venv\Scripts\alembic.exe upgrade head   # створення таблиць
.\.venv\Scripts\python.exe -m scripts.seed # тестові дані, друкує ключі вузлів
.\.venv\Scripts\uvicorn.exe app.main:app --reload
```

- Специфікація API (Swagger UI): http://localhost:8000/docs
- Тестовий користувач: `demo@aquastar.local` / `Demo12345`
- Перевірка роботи: http://localhost:8000/api/health

## Емулятор вимірювального вузла

У другому вікні, з папки `backend`, поки працює сервер. Ключ береться з виводу `scripts.seed` або з відповіді `POST /api/devices`. Ключ потрібно брати в лапки, бо він може починатися з дефіса.

```powershell
.\.venv\Scripts\python.exe -m scripts.device_emulator --key="КЛЮЧ" --once                    # один пакет
.\.venv\Scripts\python.exe -m scripts.device_emulator --key="КЛЮЧ" --interval 10             # кожні 10 с
.\.venv\Scripts\python.exe -m scripts.device_emulator --key="КЛЮЧ" --leak --once             # протікання
.\.venv\Scripts\python.exe -m scripts.device_emulator --key="КЛЮЧ" --interval 5 --offline 3  # буфер без зв'язку
```

## Тести

Тести працюють з окремою БД `aquastar_test` і самі застосовують міграції.

```powershell
.\.venv\Scripts\pytest.exe
```

## Перегляд даних у БД

```powershell
docker exec -it aquastar-db psql -U aquastar -d aquastar
```

Або через будь-який клієнт PostgreSQL: `localhost:5432`, БД, користувач і пароль — `aquastar`.

> Адреси з доменом `.local`, як у тестових користувачів, не проходять реєстрацію через API, бо це зарезервований домен. Для нових користувачів використовуйте, наприклад, `@example.com`.
