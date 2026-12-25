package ua.nure.aquastar.logic

import java.time.Instant
import kotlin.math.abs
import ua.nure.aquastar.data.LatestReading
import ua.nure.aquastar.data.instant

/** Кроки калібрування pH за двома розчинами. Час - серверний, щоб не залежати від годинника телефона. */
data class PhCalibration(val startedAt: Instant, val raw7: Double? = null, val raw4: Double? = null) {
    enum class Step { PH7, PH4, RESULT }

    val step: Step
        get() = when {
            raw7 == null -> Step.PH7
            raw4 == null -> Step.PH4
            else -> Step.RESULT
        }

    /** Придатне лише показання, зроблене після початку кроку: попереднє стосується іншого розчину. */
    fun usable(reading: LatestReading?): Double? =
        reading?.rawValue?.takeIf { instant(reading.measuredAt) > startedAt }

    /** Чи схоже, що датчик досі в першому розчині. */
    fun tooClose(raw: Double): Boolean = raw7 != null && abs(raw - raw7) < MIN_DISTANCE

    fun capture(raw: Double, now: Instant): PhCalibration = when (step) {
        Step.PH7 -> copy(startedAt = now, raw7 = raw)
        Step.PH4 -> if (tooClose(raw)) this else copy(raw4 = raw)
        Step.RESULT -> this
    }

    /** Коефіцієнти, які обчислить сервер: значення = slope · сире + offset. */
    fun coefficients(): Pair<Double, Double>? {
        val first = raw7 ?: return null
        val second = raw4 ?: return null
        val slope = (REF4 - REF7) / (second - first)
        return slope to REF7 - slope * first
    }

    companion object {
        const val REF7 = 7.0
        const val REF4 = 4.0
        const val MIN_DISTANCE = 0.5
    }
}
