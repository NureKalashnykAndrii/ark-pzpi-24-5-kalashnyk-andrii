"""Помилки бізнес-логіки. Обробник у main.py перетворює їх на HTTP-відповіді."""


class ServiceError(Exception):
    """Базова помилка: має HTTP-код і текст для клієнта."""

    status_code = 400

    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class NotFound(ServiceError):
    """Об'єкт не знайдено (або він чужий) - 404."""

    status_code = 404


class Conflict(ServiceError):
    """Дія неможлива в поточному стані - 409."""

    status_code = 409


class InvalidValue(ServiceError):
    """Неприпустиме значення - 422."""

    status_code = 422
