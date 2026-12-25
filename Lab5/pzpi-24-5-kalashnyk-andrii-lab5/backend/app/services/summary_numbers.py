"""Числа для текстового підсумку: округлення, десятковий знак мови та одиниці."""
import re
from decimal import ROUND_HALF_UP, Decimal

DIGITS = {"temperature": 1, "ph": 2, "level": 1}
UNITS = {"temperature": " °C", "ph": "", "level": " %"}
CHANGE = {"uk": ("зростання на", "зниження на", "без змін"), "en": ("increase of", "decrease of", "no change")}


def format_value(value: float, metric: str, locale: str, signed: bool = False) -> str:
    """25.234 → «25,2 °C» українською, «25.2 °C» англійською; signed - зі знаком «+» для зростання."""
    step = Decimal(1).scaleb(-DIGITS[metric])
    # + 0 прибирає знак у «-0,0»
    number = Decimal(str(value)).quantize(step, ROUND_HALF_UP) + 0
    text = f"{number:+}" if signed and number else str(number)
    return localize(text, locale) + UNITS[metric]


def describe_change(delta: float, metric: str, locale: str) -> str:
    """Зміна словами, без знака: інакше модель пише «зменшився на -0,06»."""
    up, down, same = CHANGE[locale]
    size = format_value(abs(delta), metric, locale)
    if size == format_value(0, metric, locale):
        return same
    return f"{up if delta > 0 else down} {size}"


def format_metrics(metrics: dict, locale: str) -> dict:
    """Готові рядки для моделі: їй лишається переписати їх без перетворень."""
    result = {}
    for metric, item in metrics.items():
        windows = {
            name: item[name] and {key: format_value(item[name][key], metric, locale) for key in ("min", "avg", "max")}
            for name in ("before", "after")
        }
        delta = item["delta_avg"]
        change = None if delta is None else describe_change(delta, metric, locale)
        result[metric] = {**windows, "average_change": change}
    return result


def localize(text: str, locale: str) -> str:
    """Десятковий знак мови між цифрами: кома українською, крапка англійською."""
    return re.sub(r"(?<=\d)\.(?=\d)", ",", text) if locale == "uk" else re.sub(r"(?<=\d),(?=\d)", ".", text)
