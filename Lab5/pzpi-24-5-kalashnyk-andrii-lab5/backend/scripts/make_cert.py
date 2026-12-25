"""Створює самопідписаний сертифікат TLS на 365 днів у шляхах TLS_CERT_FILE / TLS_KEY_FILE (за замовчуванням certs/).

Запуск з папки backend:  python -m scripts.make_cert
Для телефона в локальній мережі:  python -m scripts.make_cert --host 192.168.0.10
"""
import argparse

from app.config import settings
from app.services.tls import generate_self_signed


def main() -> None:
    parser = argparse.ArgumentParser(description="Самопідписаний сертифікат для HTTPS")
    parser.add_argument("--cn", default="localhost", help="Ім'я сервера (Common Name)")
    parser.add_argument("--days", type=int, default=365, help="Строк дії, діб")
    parser.add_argument("--host", action="append", default=[],
                        help="Додаткове ім'я або IP-адреса сервера; можна вказати кілька разів")
    args = parser.parse_args()

    cert_pem, key_pem = generate_self_signed(args.cn, args.days, args.host)
    for value, data in ((settings.tls_cert_file, cert_pem), (settings.tls_key_file, key_pem)):
        path = settings.resolve(value)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(f"Записано {path}")
    print("Запуск HTTPS: uvicorn app.main:app --ssl-certfile certs/server.crt --ssl-keyfile certs/server.key")


if __name__ == "__main__":
    main()
