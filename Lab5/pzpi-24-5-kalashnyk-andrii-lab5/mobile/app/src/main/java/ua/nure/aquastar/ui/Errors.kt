package ua.nure.aquastar.ui

import android.content.Context
import ua.nure.aquastar.R
import ua.nure.aquastar.data.ApiException

// Сервер пояснює відмови українською; відомі повідомлення показуємо мовою застосунку
private val KNOWN = listOf(
    "Невірний email або пароль" to R.string.error_bad_credentials,
    "В акваріума вже є вузол" to R.string.error_device_exists,
    "Подію вже усунено" to R.string.error_already_resolved,
    "Подію вже підтверджено" to R.string.error_already_acknowledged,
    "досі поза межами профілю" to R.string.error_still_outside,
    "Датчик досі фіксує протікання" to R.string.error_still_leaking,
    "досі передає недостовірні" to R.string.error_still_faulty,
    "Фото більше" to R.string.error_photo_too_large,
    "не знайдено" to R.string.error_not_found,
)

fun Context.describe(error: ApiException): String {
    val known = KNOWN.find { (text, _) -> error.detail?.contains(text) == true }
    return when {
        known != null -> getString(known.second)
        error.status == 0 -> getString(R.string.error_offline)
        error.status == -1 -> getString(R.string.error_not_aquastar)
        error.status == 401 -> getString(R.string.error_session)
        error.status == 404 -> getString(R.string.error_not_found)
        error.status == 422 -> getString(R.string.error_invalid)
        else -> getString(R.string.error_server, error.status)
    }
}
