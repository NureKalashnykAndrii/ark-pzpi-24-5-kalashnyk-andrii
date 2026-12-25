"""Сертифікат TLS сервера: інформація про термін дії, заміна, генерація самопідписаного."""
import ipaddress
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from sqlalchemy.orm import Session

from app.config import settings
from app.services.audit import audit
from app.services.errors import InvalidValue, NotFound

WARNING_DAYS = 30


def cert_info(now: datetime) -> dict:
    """Суб'єкт, видавець, строк дії, скільки днів лишилося; warning - менше 30 днів."""
    path = settings.resolve(settings.tls_cert_file)
    if not path.is_file():
        raise NotFound("Сертифікат не знайдено — створіть його: python -m scripts.make_cert")
    cert = x509.load_pem_x509_certificate(path.read_bytes())
    not_after = cert.not_valid_after_utc
    days_left = (not_after - now).days
    return {
        "cert_file": str(path),
        "subject": cert.subject.rfc4514_string(),
        "issuer": cert.issuer.rfc4514_string(),
        "self_signed": cert.subject == cert.issuer,
        "not_before": cert.not_valid_before_utc,
        "not_after": not_after,
        "days_left": days_left,
        "warning": days_left < WARNING_DAYS,
    }


def _public_bytes(public_key) -> bytes:
    return public_key.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)


def replace(db: Session, cert_pem: bytes, key_pem: bytes, user_id: int, now: datetime) -> dict:
    """Перевіряє, що сертифікат і ключ - пара (PEM, ключ без пароля), і записує їх замість поточних.

    Новий сертифікат почне діяти після перезапуску uvicorn.
    """
    try:
        cert = x509.load_pem_x509_certificate(cert_pem)
    except ValueError as exc:
        raise InvalidValue("Файл сертифіката не є PEM-сертифікатом X.509") from exc
    try:
        key = serialization.load_pem_private_key(key_pem, password=None)
    except (ValueError, TypeError) as exc:
        raise InvalidValue("Файл ключа не є приватним PEM-ключем без пароля") from exc
    if _public_bytes(cert.public_key()) != _public_bytes(key.public_key()):
        raise InvalidValue("Сертифікат і ключ не утворюють пару")
    if cert.not_valid_after_utc <= now:
        raise InvalidValue("Строк дії сертифіката вже минув")
    for value, data in ((settings.tls_cert_file, cert_pem), (settings.tls_key_file, key_pem)):
        path = settings.resolve(value)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    audit(db, user_id, "tls.upload", {"subject": cert.subject.rfc4514_string(), "not_after": cert.not_valid_after_utc})
    db.commit()
    return cert_info(now)


def _alt_names(hosts: Iterable[str]) -> list[x509.GeneralName]:
    """Імена й IP-адреси для SAN без повторів: IP має власний тип запису."""
    result = []
    for host in dict.fromkeys(["localhost", "127.0.0.1", *hosts]):
        try:
            result.append(x509.IPAddress(ipaddress.ip_address(host)))
        except ValueError:
            result.append(x509.DNSName(host))
    return result


def generate_self_signed(common_name: str = "localhost", days: int = 365, hosts: Iterable[str] = ()) -> tuple[bytes, bytes]:
    """Самопідписаний сертифікат RSA-2048 для localhost, 127.0.0.1 і hosts. Повертає (cert_pem, key_pem)."""
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, common_name), x509.NameAttribute(NameOID.ORGANIZATION_NAME, "AquaStar")])
    now = datetime.now(timezone.utc)
    cert = (
        x509.CertificateBuilder()
        .subject_name(name)
        .issuer_name(name)
        .public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(minutes=5))
        .not_valid_after(now + timedelta(days=days))
        .add_extension(x509.SubjectAlternativeName(_alt_names(hosts)), critical=False)
        # Android встановлює лише сертифікати з ознакою центру сертифікації
        .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
        .sign(key, hashes.SHA256())
    )
    cert_pem = cert.public_bytes(serialization.Encoding.PEM)
    key_pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption())
    return cert_pem, key_pem
