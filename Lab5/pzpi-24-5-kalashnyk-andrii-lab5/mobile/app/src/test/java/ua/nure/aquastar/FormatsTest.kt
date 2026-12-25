package ua.nure.aquastar

import java.time.Instant
import java.time.ZoneId
import java.util.Locale
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import ua.nure.aquastar.data.LimitsDto
import ua.nure.aquastar.data.ReadingDto
import ua.nure.aquastar.logic.AgoUnit
import ua.nure.aquastar.logic.Formats
import ua.nure.aquastar.logic.Metric
import ua.nure.aquastar.logic.ago
import ua.nure.aquastar.logic.fitInto

class FormatsTest {
    private val kyiv = ZoneId.of("Europe/Kyiv")
    private val uk = Formats(Locale.forLanguageTag("uk"), kyiv)
    private val limits = LimitsDto(24.0, 27.0, 6.5, 7.5, 80.0, 100.0)
    private fun reading(value: Double, quality: String = "valid") = ReadingDto(value, null, quality, "2026-12-24T10:00:00Z")

    @Test
    fun `числа записуються за правилами мови`() {
        assertEquals("25,5\u00A0°C", uk.metric(Metric.TEMPERATURE, 25.46))
        assertEquals("7,10", uk.metric(Metric.PH, 7.1))
        assertEquals("25.5\u00A0°C", Formats(Locale.ENGLISH, kyiv).metric(Metric.TEMPERATURE, 25.46))
        assertEquals("—", uk.metric(Metric.LEVEL, null))
        assertEquals("6,50–7,50", uk.limits(Metric.PH, limits))
    }

    @Test
    fun `час показується в поясі профілю`() {
        val time = Instant.parse("2026-12-24T22:30:00Z")
        assertTrue(uk.time(time).contains("00:30") && uk.time(time).contains("25"))
        assertTrue(Formats(Locale.forLanguageTag("uk"), ZoneId.of("UTC")).time(time).contains("22:30"))
    }

    @Test
    fun `скільки часу минуло`() {
        val now = Instant.parse("2026-12-24T10:00:00Z")
        fun check(seconds: Long, count: Long, unit: AgoUnit) = assertEquals(count to unit, ago(now.minusSeconds(seconds), now))
        check(59, 59, AgoUnit.SECOND)
        check(60, 1, AgoUnit.MINUTE)
        check(7199, 1, AgoUnit.HOUR)
        check(172800, 2, AgoUnit.DAY)
        check(-5, 0, AgoUnit.SECOND) // годинник телефона трохи відстає
    }

    @Test
    fun `вихід за межі, самі межі дозволені`() {
        assertFalse(Metric.TEMPERATURE.isOutside(reading(27.0), limits))
        assertTrue(Metric.TEMPERATURE.isOutside(reading(27.1), limits))
        assertFalse(Metric.TEMPERATURE.isOutside(reading(-127.0, "invalid"), limits))
        assertFalse(Metric.PH.isOutside(reading(3.0), null))
    }

    @Test
    fun `фото зменшується зі збереженням пропорцій`() {
        assertEquals(1600 to 1200, fitInto(4000, 3000, 1600))
        assertEquals(900 to 1600, fitInto(2250, 4000, 1600))
        assertEquals(800 to 600, fitInto(800, 600, 1600))
    }
}
