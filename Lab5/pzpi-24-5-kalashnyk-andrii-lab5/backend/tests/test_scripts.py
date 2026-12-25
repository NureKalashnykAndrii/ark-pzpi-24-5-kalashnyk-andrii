"""Скрипти розгортання: сертифікат для локальної мережі та перевірка навантаження."""
import asyncio
import ipaddress
import sys

import httpx
from cryptography import x509

from app.config import settings
from scripts import load_test, make_cert


def test_make_cert_adds_hosts_and_ca_flag(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["make_cert", "--host", "192.168.0.10", "--host", "aqua.lan", "--host", "localhost"])
    make_cert.main()
    cert = x509.load_pem_x509_certificate(settings.resolve(settings.tls_cert_file).read_bytes())
    names = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert names.get_values_for_type(x509.DNSName) == ["localhost", "aqua.lan"]
    assert names.get_values_for_type(x509.IPAddress) == [ipaddress.ip_address("127.0.0.1"), ipaddress.ip_address("192.168.0.10")]
    assert cert.extensions.get_extension_for_class(x509.BasicConstraints).value.ca is True


def test_percentile():
    values = [float(v) for v in range(1, 101)]
    assert load_test.percentile(values, 95) == 95
    assert load_test.percentile([3.0], 95) == 3.0


def test_load_test_only_reads_and_counts_errors():
    methods = []

    def handler(request: httpx.Request) -> httpx.Response:
        methods.append(request.method)
        if request.url.path == "/api/aquariums":
            return httpx.Response(200, json=[{"id": 1}])
        return httpx.Response(500 if request.url.path == "/api/profiles" else 200, json=[])

    async def scenario():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler), base_url="http://test") as client:
            return await load_test.run(client, users=3, requests=10)

    times, errors, elapsed = asyncio.run(scenario())
    assert len(times) == 10 and errors == 2  # /api/profiles - третя з п'яти адрес
    assert set(methods) == {"GET"}
    assert "помилок: 2" in load_test.report(times, errors, elapsed)
