package ua.nure.aquastar

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import ua.nure.aquastar.data.EventDto
import ua.nure.aquastar.logic.planNotifications
import ua.nure.aquastar.logic.pollDelaySeconds

class EventPickerTest {
    private fun event(id: Long, notified: String?) =
        EventDto(id, "leak", "active", "2026-12-24T10:00:00Z", notified, "leak", 1.0, 1, "Вітальня")

    @Test
    fun `нова подія показується один раз`() {
        val first = planNotifications(listOf(event(1, "10:00")), emptyMap())
        assertEquals(listOf(1L), first.show.map { it.id })
        assertTrue(planNotifications(listOf(event(1, "10:00")), first.seen).show.isEmpty())
    }

    @Test
    fun `нагадування сервера показується знову`() {
        val plan = planNotifications(listOf(event(1, "10:15"), event(2, "10:00")), mapOf(1L to "10:00", 2L to "10:00"))
        assertEquals(listOf(1L), plan.show.map { it.id })
        assertEquals("10:15", plan.seen[1L])
    }

    @Test
    fun `подія без сповіщення сервера теж показується один раз`() {
        val first = planNotifications(listOf(event(1, null)), emptyMap())
        assertEquals(1, first.show.size)
        assertTrue(planNotifications(listOf(event(1, null)), first.seen).show.isEmpty())
    }

    @Test
    fun `підтверджена або усунена подія зникає зі шторки`() {
        val plan = planNotifications(listOf(event(2, "10:00")), mapOf(1L to "10:00", 2L to "10:00"))
        assertEquals(setOf(1L), plan.cancel)
        assertEquals(setOf(2L), plan.seen.keys)
    }

    @Test
    fun `без зв'язку пауза зростає до хвилини`() = assertEquals(listOf(15L, 30L, 60L, 60L), (0..3).map(::pollDelaySeconds))
}
