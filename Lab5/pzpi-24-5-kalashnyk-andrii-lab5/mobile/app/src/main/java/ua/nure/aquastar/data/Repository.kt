package ua.nure.aquastar.data

import java.io.IOException
import java.time.Duration
import java.time.Instant
import java.util.concurrent.TimeUnit
import kotlinx.coroutines.flow.first
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory

/** Помилка запиту. status 0 - немає зв'язку; detail - пояснення сервера. */
class ApiException(val status: Int, val detail: String?, cause: Throwable) : Exception(detail, cause)

/** Єдине місце, де застосунок звертається до сервера. */
class Repository(val settings: SettingsStore) {
    private val json = Json { ignoreUnknownKeys = true }

    // Наскільки годинник сервера відрізняється від годинника телефона
    @Volatile private var clockOffset: Duration = Duration.ZERO

    // Перенаправлення вимкнено: воно могло б вивести запит з токеном на іншу, незахищену адресу
    private val client = OkHttpClient.Builder()
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .followRedirects(false)
        .followSslRedirects(false)
        .addInterceptor { chain ->
            chain.proceed(chain.request()).also { response ->
                response.headers.getInstant("Date")?.let { clockOffset = Duration.between(Instant.now(), it) }
            }
        }
        .build()

    fun serverNow(): Instant = Instant.now() + clockOffset

    /** Перевіряє адресу, ще не зберігаючи її. */
    suspend fun check(server: String) {
        val status = guard { api(server, null).health().status }
        if (status != "ok") throw ApiException(503, null, IllegalStateException(status))
    }

    suspend fun login(server: String, email: String, password: String) {
        val (token, user) = guard {
            val token = api(server, null).login(email, password).accessToken
            token to api(server, token).me()
        }
        settings.setServer(server)
        settings.signIn(token, user)
    }

    /** Виконує запит від імені користувача; 401 завершує сеанс. */
    suspend fun <T> call(block: suspend Api.() -> T): T {
        val current = settings.flow.first()
        try {
            return guard { api(current.server, current.token).block() }
        } catch (e: ApiException) {
            // Не чіпаємо новий сеанс, якщо користувач устиг увійти знову
            if (e.status == 401 && settings.flow.first().token == current.token) settings.signOut()
            throw e
        }
    }

    suspend fun addPhoto(maintenanceId: Long, jpeg: ByteArray): MaintenanceDto {
        val body = jpeg.toRequestBody("image/jpeg".toMediaType())
        return call { addPhoto(maintenanceId, MultipartBody.Part.createFormData("file", "photo.jpg", body)) }
    }

    /** Повертає вузлу інтервал, який був до калібрування. Без зв'язку спробує наступного разу. */
    suspend fun restoreInterval() {
        val pending = settings.pendingInterval.first() ?: return
        try {
            call { setInterval(pending.deviceId, DeviceInterval(pending.intervalS)) }
            settings.setPendingInterval(null)
        } catch (e: ApiException) {
            if (e.status == 404) settings.setPendingInterval(null) // вузол уже видалено
        }
    }

    private fun api(server: String, token: String?): Api {
        val http = if (token == null) client else client.newBuilder().addInterceptor { chain ->
            chain.proceed(chain.request().newBuilder().header("Authorization", "Bearer $token").build())
        }.build()
        return Retrofit.Builder()
            .baseUrl("$server/")
            .client(http)
            .addConverterFactory(json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(Api::class.java)
    }

    private suspend fun <T> guard(block: suspend () -> T): T = try {
        block()
    } catch (e: HttpException) {
        throw ApiException(e.code(), detail(e), e)
    } catch (e: IOException) {
        throw ApiException(0, null, e)
    } catch (e: SerializationException) {
        throw ApiException(-1, null, e) // за адресою відповідає не AquaStar
    }

    private fun detail(e: HttpException): String? = runCatching {
        json.parseToJsonElement(e.response()?.errorBody()?.string().orEmpty()).jsonObject["detail"]?.jsonPrimitive?.content
    }.getOrNull()
}
