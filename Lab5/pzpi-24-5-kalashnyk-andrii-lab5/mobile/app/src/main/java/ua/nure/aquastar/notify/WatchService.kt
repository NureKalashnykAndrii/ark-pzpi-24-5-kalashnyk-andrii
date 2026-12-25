package ua.nure.aquastar.notify

import android.content.Context
import android.content.Intent
import android.content.pm.ServiceInfo
import android.os.Build
import android.os.PowerManager
import androidx.core.app.ServiceCompat
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleService
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import ua.nure.aquastar.app
import ua.nure.aquastar.data.ApiException
import ua.nure.aquastar.logic.planNotifications
import ua.nure.aquastar.logic.pollDelaySeconds

/** Служба переднього плану: опитує сервер і показує сповіщення про активні події. */
class WatchService : LifecycleService() {
    private var polling: Job? = null
    private var online = true
    private val mutex = Mutex()
    private lateinit var wakeLock: PowerManager.WakeLock
    private val notifications get() = Notifications(this, app.settings.value)

    override fun onCreate() {
        super.onCreate()
        // Процесор не засинає між опитуваннями, інакше протікання вночі лишилося б непоміченим
        wakeLock = getSystemService(PowerManager::class.java).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "aquastar:watch")
    }

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        super.onStartCommand(intent, flags, startId)
        val type = if (Build.VERSION.SDK_INT >= 34) ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE else 0
        ServiceCompat.startForeground(this, Notifications.WATCH_ID, notifications.watching(online), type)

        val eventId = intent?.takeIf { it.action == ACKNOWLEDGE }?.getLongExtra(EVENT_ID, -1) ?: -1
        val settings = app.settings.value
        when {
            settings.token == null -> stopSelf()
            settings.watch -> {
                startPolling()
                if (eventId >= 0) lifecycleScope.launch { acknowledge(eventId) }
            }
            // Стеження вже вимкнено, але сповіщення лишилося в шторці: виконуємо лише кнопку
            eventId >= 0 -> lifecycleScope.launch {
                acknowledge(eventId)
                stopSelf()
            }
            else -> stopSelf()
        }
        return START_STICKY
    }

    private fun startPolling() {
        if (polling?.isActive == true) return
        if (!wakeLock.isHeld) wakeLock.acquire()
        polling = lifecycleScope.launch {
            var failures = 0
            while (true) {
                failures = if (poll()) 0 else failures + 1
                if (app.repository.settings.flow.first().token == null) return@launch stopSelf() // сеанс завершився
                if (online != (failures == 0)) {
                    online = failures == 0
                    notifications.updateWatching(online)
                }
                delay(pollDelaySeconds(failures) * 1000)
            }
        }
    }

    /** Одне опитування; false - сервер не відповів. */
    private suspend fun poll(): Boolean = mutex.withLock {
        val store = app.repository.settings
        val active = try {
            app.repository.call { events("active") }
        } catch (_: ApiException) {
            return false
        }
        val plan = planNotifications(active, store.seenEvents.first())
        plan.cancel.forEach(notifications::cancel)
        plan.show.forEach(notifications::show)
        store.setSeenEvents(plan.seen)
        true
    }

    private suspend fun acknowledge(eventId: Long) {
        try {
            app.repository.call { acknowledge(eventId) }
            notifications.cancel(eventId)
        } catch (e: ApiException) {
            // 409 - подію вже підтверджено або усунено деінде; без зв'язку сповіщення лишається
            if (e.status == 409 || e.status == 404) notifications.cancel(eventId)
        }
    }

    override fun onDestroy() {
        if (wakeLock.isHeld) wakeLock.release()
        if (app.settings.value.token == null) notifications.cancelAll()
        super.onDestroy()
    }

    companion object {
        const val ACKNOWLEDGE = "ua.nure.aquastar.ACKNOWLEDGE"
        const val EVENT_ID = "event_id"

        fun start(context: Context) = ContextCompat.startForegroundService(context, Intent(context, WatchService::class.java))
    }
}
