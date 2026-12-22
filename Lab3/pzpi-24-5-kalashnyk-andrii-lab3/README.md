# AquaStar — програмна система для моніторингу акваріумів

Серверна частина системи: база даних, REST API, бізнес-логіка та адміністрування.

Система лише спостерігає і попереджає, нічим не керує. Вимірювальний вузол на ESP32 вимірює температуру, pH, рівень води і протікання та надсилає показання на сервер по HTTP. Сервер зберігає показання, профілі допустимих меж, журнал обслуговування і калібрування датчиків.

## Бізнес-логіка

- **Контроль якості** кожного показання: `invalid` — поза фізичним діапазоном (напр. −127 °C при обриві DS18B20), `suspect` — різкий стрибок за ≤ 15 хв або 30 однакових значень поспіль, інакше `valid`.
- **Правила і події**: `out_of_range` — 3 достовірні показання поспіль поза межами профілю; `leak` — одразу; `sensor_fault` — 3 недостовірні поспіль. Однакова відкрита подія не дублюється. Події підтверджуються (`acknowledge`) і усуваються (`resolve`) лише після повернення параметра в норму.
- **Сповіщення**: зараз — рядок `СПОВІЩЕННЯ: …` у лозі сервера; непідтверджені повторюються кожні 15 хв.
- **Агрегати** min/avg/max за годину (UTC) і добу (за поясом власника) — зберігаються довше за сирі показання.
- **Порівняння «до/після» обслуговування** за 24 год і короткий **текстовий підсумок** (Google Gemini; без ключа або при помилці — шаблоном з тих самих цифр). У модель потрапляють лише тип обслуговування і цифри.
- **Нагадування про калібрування**, **очищення** старих показань (90 днів, крім тих, що спричинили події), **копія власних даних** (GDPR).
- **Фоновий планувальник** (повтор сповіщень, агрегати, підсумки, очищення, резервна копія) працює всередині сервера; вимикається `SCHEDULER_ENABLED=false`.

## Адміністрування (`/api/admin/*`, лише роль `admin`)

Користувачі (пошук, роль, блокування), вимірювальні вузли (стан зв'язку, відкликання і заміна ключа), системні параметри з перевіркою меж, журнал аудиту з фільтрами, статистика системи, резервні копії (створення, завантаження, імпорт, відновлення), експорт таблиць у JSON/CSV, сертифікат TLS, ручний запуск фонових задач.

## Технології

Python 3.10, FastAPI, PostgreSQL 16 (Docker), SQLAlchemy 2, Alembic, Pydantic v2, JWT, bcrypt, httpx (Gemini API), cryptography (TLS), pytest.

## Структура

```
docker-compose.yml        PostgreSQL 16: робоча БД aquastar і тестова aquastar_test
docker/postgres-init/     скрипт створення тестової БД
backend/
  app/
    models.py             ORM-моделі (11 таблиць)
    crud/                 функції роботи з БД
    services/             бізнес-логіка: якість, правила, події, агрегати, підсумки, резервні копії, аудит, планувальник
    routers/              ендпоінти REST API (admin.py — адміністрування)
    schemas/              Pydantic-схеми запитів і відповідей
    security.py, deps.py  паролі, JWT, ключі пристроїв, автентифікація
  alembic/                міграції схеми БД
  scripts/seed.py         тестові дані
  scripts/device_emulator.py  емулятор вимірювального вузла ESP32
  scripts/make_cert.py    самопідписаний сертифікат для HTTPS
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
- Тестовий користувач: `demo@aquastar.local` / `Demo12345`, адміністратор: `admin@aquastar.local` / `Admin12345`
- Перевірка роботи: http://localhost:8000/api/health

## Емулятор вимірювального вузла

У другому вікні, з папки `backend`, поки працює сервер. Ключ береться з виводу `scripts.seed` або з відповіді `POST /api/devices`. Ключ потрібно брати в лапки, бо він може починатися з дефіса.

```powershell
.\.venv\Scripts\python.exe -m scripts.device_emulator --key="КЛЮЧ" --once                    # один пакет
.\.venv\Scripts\python.exe -m scripts.device_emulator --key="КЛЮЧ" --interval 10             # кожні 10 с
.\.venv\Scripts\python.exe -m scripts.device_emulator --key="КЛЮЧ" --leak --once             # протікання
.\.venv\Scripts\python.exe -m scripts.device_emulator --key="КЛЮЧ" --interval 5 --offline 3  # буфер без зв'язку
.\.venv\Scripts\python.exe -m scripts.device_emulator --key="КЛЮЧ" --interval 10 --scenario hot   # перегрів
```

Сценарії `--scenario`: `normal`, `hot` (температура вище межі профілю → подія `out_of_range`), `fault` (−127 °C → `sensor_fault`), `stuck` (одне й те саме значення → якість `suspect`). Емулятор друкує відповідь сервера, зокрема кількість нових подій. Поки є відкрита подія того самого типу, нова не створюється — спершу усуньте стару.

## Текстові підсумки (Gemini)

У `backend/.env` вкажіть `GEMINI_API_KEY` (безкоштовний ключ: https://aistudio.google.com/apikey). Модель за замовчуванням — `gemini-3.1-flash-lite`, змінюється в `GEMINI_MODEL`. Якщо модель перевантажена (503/429/таймаут), запит повторюється до 3 разів (паузи 2 і 4 с), далі по черзі пробуються запасні моделі з `GEMINI_FALLBACK_MODELS` (через кому). Без ключа підсумок будується шаблоном. Не більше `llm_daily_limit` звернень до моделі за добу.

## HTTPS

За замовчуванням сервер працює по HTTP (так простіше для емулятора і Wokwi). Для HTTPS:

```powershell
.\.venv\Scripts\python.exe -m scripts.make_cert   # certs/server.crt і certs/server.key на 365 днів
.\.venv\Scripts\uvicorn.exe app.main:app --ssl-certfile certs/server.crt --ssl-keyfile certs/server.key
```

Стан сертифіката — `GET /api/admin/tls`, заміна — `POST /api/admin/tls`.

## Резервні копії

`POST /api/admin/backups` — JSON усіх таблиць у gzip, файли в `backend/backups/` (зберігаються останні `backup_keep`). Відновлення — `POST /api/admin/backups/{name}/restore`, замінює всі дані однією транзакцією. **Фото (`backend/media/`) у копію не входять** — їх треба копіювати окремо.

## Тести

Тести працюють з окремою БД `aquastar_test` і самі застосовують міграції. Фоновий планувальник у тестах вимкнений, до Gemini тести не звертаються (відповіді моделі імітуються).

```powershell
.\.venv\Scripts\pytest.exe
```

## Перегляд даних у БД

```powershell
docker exec -it aquastar-db psql -U aquastar -d aquastar
```

Або через будь-який клієнт PostgreSQL: `localhost:5432`, БД, користувач і пароль — `aquastar`.

> Адреси з доменом `.local`, як у тестових користувачів, не проходять реєстрацію через API, бо це зарезервований домен. Для нових користувачів використовуйте, наприклад, `@example.com`.
