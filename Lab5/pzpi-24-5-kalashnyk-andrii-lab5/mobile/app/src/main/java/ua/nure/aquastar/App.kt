package ua.nure.aquastar

import android.app.Application
import android.content.Context
import android.content.res.Configuration
import java.util.Locale
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.runBlocking
import ua.nure.aquastar.data.Repository
import ua.nure.aquastar.data.Settings
import ua.nure.aquastar.data.SettingsStore

class App : Application() {
    /** Для дій, що мають завершитися й після закриття екрана. */
    val scope = CoroutineScope(SupervisorJob() + Dispatchers.Main.immediate)

    lateinit var repository: Repository
        private set
    lateinit var settings: StateFlow<Settings>
        private set

    override fun onCreate() {
        super.onCreate()
        val store = SettingsStore(this)
        repository = Repository(store)
        // Мова й сеанс потрібні ще до першого кадру, тому один раз чекаємо на читання маленького файла
        settings = store.flow.stateIn(scope, SharingStarted.Eagerly, runBlocking { store.flow.first() })
    }
}

val Context.app: App get() = applicationContext as App

/** Контекст із мовою, вибраною в застосунку, а не в системі. */
fun Context.localized(language: String): Context {
    // Порожня конфігурація з самою мовою: решта (поворот, розмір шрифту) лишається системною
    val configuration = Configuration().apply { setLocale(Locale.forLanguageTag(language)) }
    return createConfigurationContext(configuration)
}
