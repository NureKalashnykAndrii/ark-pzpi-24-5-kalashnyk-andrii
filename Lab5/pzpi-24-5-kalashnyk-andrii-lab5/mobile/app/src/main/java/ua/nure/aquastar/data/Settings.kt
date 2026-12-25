package ua.nure.aquastar.data

import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import java.util.Locale
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json
import ua.nure.aquastar.logic.ServerAddress

private val Context.store by preferencesDataStore("settings")

/** Інтервал вузла, який треба повернути після калібрування. */
@Serializable
data class PendingInterval(val deviceId: Long, val intervalS: Int)

data class Settings(
    val server: String,
    val email: String,
    val token: String?,
    val language: String,
    val timezone: String,
    val watch: Boolean,
)

/** Налаштування у внутрішньому сховищі застосунку; з резервних копій Android їх вилучено. */
class SettingsStore(context: Context) {
    private val store = context.store

    val flow: Flow<Settings> = store.data.map {
        Settings(
            server = it[SERVER] ?: ServerAddress.DEFAULT,
            email = it[EMAIL].orEmpty(),
            token = it[TOKEN],
            language = it[LANGUAGE] ?: if (Locale.getDefault().language == "en") "en" else "uk",
            timezone = it[TIMEZONE] ?: "Europe/Kyiv",
            watch = it[WATCH] ?: false,
        )
    }

    val seenEvents: Flow<Map<Long, String>> = store.data.map { decode<Map<Long, String>>(it[SEEN]) ?: emptyMap() }
    val pendingInterval: Flow<PendingInterval?> = store.data.map { decode<PendingInterval>(it[PENDING]) }

    suspend fun setServer(url: String) = put {
        if (it[SERVER] != url) it.remove(PENDING) // на іншому сервері під цим номером чужий вузол
        it[SERVER] = url
    }

    suspend fun signIn(token: String, user: UserDto) = put {
        it[TOKEN] = token
        it[EMAIL] = user.email
        it[LANGUAGE] = user.locale
        it[TIMEZONE] = user.timezone
    }

    suspend fun signOut() = put {
        it.remove(TOKEN)
        it.remove(SEEN)
        it[WATCH] = false
    }

    suspend fun setUser(user: UserDto) = put {
        it[LANGUAGE] = user.locale
        it[TIMEZONE] = user.timezone
    }

    suspend fun setWatch(on: Boolean) = put { it[WATCH] = on }

    suspend fun setSeenEvents(seen: Map<Long, String>) = put { it[SEEN] = Json.encodeToString(seen) }

    suspend fun setPendingInterval(value: PendingInterval?) = put {
        if (value == null) it.remove(PENDING) else it[PENDING] = Json.encodeToString(value)
    }

    private suspend fun put(change: (androidx.datastore.preferences.core.MutablePreferences) -> Unit) {
        store.edit { change(it) }
    }

    private inline fun <reified T> decode(text: String?): T? =
        text?.let { runCatching { Json.decodeFromString<T>(it) }.getOrNull() }

    private companion object {
        val SERVER = stringPreferencesKey("server")
        val EMAIL = stringPreferencesKey("email")
        val TOKEN = stringPreferencesKey("token")
        val LANGUAGE = stringPreferencesKey("language")
        val TIMEZONE = stringPreferencesKey("timezone")
        val WATCH = booleanPreferencesKey("watch")
        val SEEN = stringPreferencesKey("seen_events")
        val PENDING = stringPreferencesKey("pending_interval")
    }
}
