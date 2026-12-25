package ua.nure.aquastar.logic

import java.text.NumberFormat
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Locale
import ua.nure.aquastar.data.LimitsDto
import ua.nure.aquastar.data.ReadingDto

enum class AgoUnit { SECOND, MINUTE, HOUR, DAY }

/** Числа й дати мовою застосунку; час - у поясі профілю користувача. */
class Formats(val locale: Locale, val zone: ZoneId) {
    private val dateTime = DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM, FormatStyle.SHORT)
        .withLocale(locale).withZone(zone)

    fun number(value: Double?, digits: Int): String {
        if (value == null) return "—"
        val format = NumberFormat.getInstance(locale)
        format.minimumFractionDigits = digits
        format.maximumFractionDigits = digits
        return format.format(value)
    }

    fun metric(metric: Metric, value: Double?): String =
        if (value == null) "—" else listOf(number(value, metric.digits), metric.unit).filter { it.isNotEmpty() }.joinToString("\u00A0")

    fun limits(metric: Metric, limits: LimitsDto): String {
        val (low, high) = metric.range(limits)
        return "${number(low, metric.digits)}–${number(high, metric.digits)}"
    }

    fun time(value: Instant?): String = if (value == null) "—" else dateTime.format(value)
}

/** Скільки минуло: число та одиниця для показу «3 хвилини тому». */
fun ago(from: Instant, now: Instant): Pair<Long, AgoUnit> {
    val seconds = (now.epochSecond - from.epochSecond).coerceAtLeast(0)
    return when {
        seconds < 60 -> seconds to AgoUnit.SECOND
        seconds < 3600 -> seconds / 60 to AgoUnit.MINUTE
        seconds < 86400 -> seconds / 3600 to AgoUnit.HOUR
        else -> seconds / 86400 to AgoUnit.DAY
    }
}

/** Параметри води: назва в API, одиниця, знаки після коми, межі в профілі. */
enum class Metric(val key: String, val unit: String, val digits: Int, val range: (LimitsDto) -> Pair<Double, Double>) {
    TEMPERATURE("temperature", "°C", 1, { it.tempMin to it.tempMax }),
    PH("ph", "", 2, { it.phMin to it.phMax }),
    LEVEL("level", "%", 1, { it.levelMin to it.levelMax }),
    ;

    /** Недостовірне значення з межами не порівнюється. */
    fun isOutside(reading: ReadingDto?, limits: LimitsDto?): Boolean {
        if (reading == null || limits == null || reading.quality == "invalid") return false
        val (low, high) = range(limits)
        return reading.value < low || reading.value > high
    }

    companion object {
        fun of(key: String): Metric? = entries.find { it.key == key }
    }
}

/** Розмір фото після зменшення: довша сторона не більша за limit, пропорції збережено. */
fun fitInto(width: Int, height: Int, limit: Int): Pair<Int, Int> {
    val longest = maxOf(width, height)
    if (longest <= limit) return width to height
    val scale = limit.toDouble() / longest
    return maxOf(1, Math.round(width * scale).toInt()) to maxOf(1, Math.round(height * scale).toInt())
}
