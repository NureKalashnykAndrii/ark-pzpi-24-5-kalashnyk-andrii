"""Числа в текстовому підсумку: округлення, десятковий знак, одиниці."""
import pytest

from app.services.llm import _model_payload, template_summary
from app.services.summary_numbers import describe_change, format_value, localize


def window(avg: float) -> dict:
    return {"min": avg - 1, "avg": avg, "max": avg + 1, "count": 144}


DATA = {
    "type": "filter_cleaning",
    "window_hours": 24,
    "metrics": {
        "temperature": {"before": window(25.234), "after": window(25.569), "delta_avg": 0.335},
        "ph": {"before": window(7.047), "after": window(6.987), "delta_avg": -0.06},
        "level": {"before": window(97.862), "after": None, "delta_avg": None},
    },
}


@pytest.mark.parametrize(
    ("value", "metric", "signed", "expected"),
    [
        (25.25, "temperature", False, "25,3 °C"),
        (6.9549, "ph", False, "6,95"),
        (8, "level", True, "+8,0 %"),
        (-0.04, "level", True, "0,0 %"),
    ],
)
def test_format_value(value, metric, signed, expected):
    assert format_value(value, metric, "uk", signed) == expected
    assert format_value(value, metric, "en", signed) == expected.replace(",", ".")


def test_template_numbers():
    uk, en = template_summary(DATA, "uk"), template_summary(DATA, "en")
    assert "Температура: середнє 25,2 °C → 25,6 °C (+0,3 °C)." in uk
    assert "pH: середнє 7,05 → 6,99 (-0,06)." in uk and "недостатньо даних" in uk
    assert "Temperature: average 25.2 °C → 25.6 °C (+0.3 °C)." in en and "average 7.05 → 6.99 (-0.06)." in en


def test_model_gets_ready_numbers():
    metrics = _model_payload(DATA, "uk")["metrics"]
    assert metrics["temperature"]["before"] == {"min": "24,2 °C", "avg": "25,2 °C", "max": "26,2 °C"}
    assert metrics["ph"]["average_change"] == "зниження на 0,06" and metrics["level"]["after"] is None
    assert _model_payload(DATA, "en")["metrics"]["ph"]["before"]["avg"] == "7.05"


def test_change_in_words():
    assert describe_change(0.335, "temperature", "uk") == "зростання на 0,3 °C"
    assert describe_change(-0.4, "level", "en") == "decrease of 0.4 %"
    assert describe_change(-0.04, "level", "uk") == "без змін"


def test_localize_changes_only_decimal_marks():
    assert localize("Було 7.4. Стало 7.0.", "uk") == "Було 7,4. Стало 7,0."
    assert localize("From 7,4, then 7.0.", "en") == "From 7.4, then 7.0."
