package ua.nure.aquastar.notify

import android.app.Notification
import android.app.NotificationChannel
import android.app.NotificationManager
import android.app.PendingIntent
import android.content.Context
import android.content.Intent
import androidx.core.app.NotificationCompat
import java.time.ZoneId
import java.util.Locale
import ua.nure.aquastar.MainActivity
import ua.nure.aquastar.R
import ua.nure.aquastar.data.EventDto
import ua.nure.aquastar.data.Settings
import ua.nure.aquastar.data.instant
import ua.nure.aquastar.localized
import ua.nure.aquastar.logic.Formats
import ua.nure.aquastar.logic.Metric
import ua.nure.aquastar.ui.eventName
import ua.nure.aquastar.ui.metricName

/** Канали й тексти сповіщень мовою застосунку. */
class Notifications(service: Context, settings: Settings) {
    private val context = service.localized(settings.language)
    private val manager = service.getSystemService(NotificationManager::class.java)
    private val formats = Formats(
        Locale.forLanguageTag(settings.language),
        runCatching { ZoneId.of(settings.timezone) }.getOrDefault(ZoneId.systemDefault()),
    )

    init {
        channel(WATCH, R.string.channel_watch, NotificationManager.IMPORTANCE_LOW)
        channel(EVENTS, R.string.channel_events, NotificationManager.IMPORTANCE_DEFAULT)
        channel(LEAK, R.string.channel_leak, NotificationManager.IMPORTANCE_HIGH)
    }

    private fun channel(id: String, name: Int, importance: Int) =
        manager.createNotificationChannel(NotificationChannel(id, context.getString(name), importance))

    /** Постійний рядок служби. */
    fun watching(online: Boolean): Notification = NotificationCompat.Builder(context, WATCH)
        .setSmallIcon(R.drawable.ic_drop)
        .setContentTitle(context.getString(if (online) R.string.watch_active else R.string.watch_offline))
        .setContentIntent(openApp())
        .setOngoing(true)
        .setOnlyAlertOnce(true)
        .build()

    fun updateWatching(online: Boolean) = manager.notify(WATCH_ID, watching(online))

    fun show(event: EventDto) {
        val leak = event.type == "leak"
        val text = Metric.of(event.metric)?.let { "${context.getString(metricName(it))}: ${formats.metric(it, event.value)}. " }.orEmpty()
        val acknowledge = Intent(context, WatchService::class.java)
            .setAction(WatchService.ACKNOWLEDGE)
            .putExtra(WatchService.EVENT_ID, event.id)
        val builder = NotificationCompat.Builder(context, if (leak) LEAK else EVENTS)
            .setSmallIcon(if (leak) R.drawable.ic_drop else R.drawable.ic_warning)
            .setContentTitle(context.getString(R.string.notification_title, event.aquariumName, context.getString(eventName(event.type))))
            .setContentText(text + formats.time(instant(event.createdAt)))
            .setCategory(if (leak) NotificationCompat.CATEGORY_ALARM else NotificationCompat.CATEGORY_STATUS)
            .setPriority(if (leak) NotificationCompat.PRIORITY_MAX else NotificationCompat.PRIORITY_DEFAULT)
            .setContentIntent(openApp())
            .setAutoCancel(true)
            .addAction(
                R.drawable.ic_check, context.getString(R.string.event_acknowledge),
                PendingIntent.getForegroundService(context, event.id.toInt(), acknowledge, FLAGS),
            )
        manager.notify(TAG, event.id.toInt(), builder.build())
    }

    fun cancel(eventId: Long) = manager.cancel(TAG, eventId.toInt())

    fun cancelAll() = manager.activeNotifications.filter { it.tag == TAG }.forEach { manager.cancel(TAG, it.id) }

    private fun openApp(): PendingIntent =
        PendingIntent.getActivity(context, 0, Intent(context, MainActivity::class.java), FLAGS)

    companion object {
        const val WATCH_ID = 1
        private const val WATCH = "watch"
        private const val EVENTS = "events"
        private const val LEAK = "leak"
        private const val TAG = "event"
        private const val FLAGS = PendingIntent.FLAG_IMMUTABLE or PendingIntent.FLAG_UPDATE_CURRENT
    }
}
