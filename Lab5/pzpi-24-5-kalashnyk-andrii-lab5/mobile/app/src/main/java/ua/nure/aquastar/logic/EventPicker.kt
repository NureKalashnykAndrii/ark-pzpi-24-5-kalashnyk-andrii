package ua.nure.aquastar.logic

import ua.nure.aquastar.data.EventDto

/** Що змінилося після опитування сервера. seen: id події → час сповіщення сервера, який уже показано. */
data class NotificationPlan(val show: List<EventDto>, val cancel: Set<Long>, val seen: Map<Long, String>)

/**
 * Вибирає події для сповіщення: нові й ті, про які сервер нагадав знову (оновив last_notified_at).
 * Події, що вже не активні, прибирає зі шторки.
 */
fun planNotifications(active: List<EventDto>, seen: Map<Long, String>): NotificationPlan {
    val stamps = active.associate { it.id to (it.lastNotifiedAt ?: it.createdAt) }
    return NotificationPlan(
        show = active.filter { seen[it.id] != stamps[it.id] },
        cancel = seen.keys - stamps.keys,
        seen = stamps,
    )
}

/** Пауза до наступного опитування: 15 с, а без зв'язку - 30 і далі 60 с. */
fun pollDelaySeconds(failures: Int): Long = when (failures) {
    0 -> 15
    1 -> 30
    else -> 60
}
