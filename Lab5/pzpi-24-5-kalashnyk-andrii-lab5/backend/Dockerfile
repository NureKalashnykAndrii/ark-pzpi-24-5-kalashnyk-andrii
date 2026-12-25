FROM python:3.10-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
WORKDIR /backend

# Залежності - окремим шаром: зміна коду не змушує встановлювати їх знову
COPY requirements.txt .
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.txt

COPY . .

EXPOSE 8000

# Один процес: планувальник працює всередині сервера, і другий процес дублював би його задачі.
# Заголовкам X-Forwarded-* можна довіряти: ззовні до сервера звертається лише контейнер web.
CMD ["sh", "-c", "{ test -f certs/server.crt || python -m scripts.make_cert; } && alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --forwarded-allow-ips '*'"]
