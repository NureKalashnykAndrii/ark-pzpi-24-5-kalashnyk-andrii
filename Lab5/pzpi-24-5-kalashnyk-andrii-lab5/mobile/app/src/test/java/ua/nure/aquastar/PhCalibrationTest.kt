package ua.nure.aquastar

import java.time.Instant
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import ua.nure.aquastar.data.LatestReading
import ua.nure.aquastar.logic.PhCalibration
import ua.nure.aquastar.logic.PhCalibration.Step

class PhCalibrationTest {
    private val start = Instant.parse("2026-12-24T10:00:00Z")
    private fun reading(time: String, raw: Double?) = LatestReading("ph", 7.0, raw, time)

    @Test
    fun `приймається лише показання, новіше за початок кроку`() {
        val steps = PhCalibration(start)
        assertNull(steps.usable(null))
        assertNull(steps.usable(reading("2026-12-24T09:59:59Z", 7.1)))
        assertNull(steps.usable(reading("2026-12-24T10:00:00Z", 7.1)))
        assertNull(steps.usable(reading("2026-12-24T10:00:05Z", null)))
        assertEquals(7.1, steps.usable(reading("2026-12-24T12:00:05+02:00", 7.1))!!, 0.0)
    }

    @Test
    fun `показання з першого розчину не підходить для другого кроку`() {
        val second = PhCalibration(start).capture(7.1, start.plusSeconds(30))
        assertEquals(Step.PH4, second.step)
        assertNull(second.usable(reading("2026-12-24T10:00:20Z", 7.1)))
        assertEquals(4.1, second.usable(reading("2026-12-24T10:00:40Z", 4.1))!!, 0.0)
    }

    @Test
    fun `майже однакове значення не фіксується`() {
        val second = PhCalibration(start).capture(7.1, start)
        assertTrue(second.tooClose(6.8))
        assertEquals(second, second.capture(6.8, start))
    }

    @Test
    fun `коефіцієнти переводять сирі значення в еталонні`() {
        val steps = PhCalibration(start)
        assertNull(steps.coefficients())
        val done = steps.capture(7.15, start).capture(4.12, start)
        assertEquals(Step.RESULT, done.step)
        val (slope, offset) = done.coefficients()!!
        assertEquals(7.0, slope * 7.15 + offset, 1e-9)
        assertEquals(4.0, slope * 4.12 + offset, 1e-9)
    }
}
