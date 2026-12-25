package ua.nure.aquastar.logic

private val CODE = Regex("aquastar:([A-Za-z0-9_-]{1,128})")

/** Токен акваріума з QR-коду «aquastar:<token>» або null, якщо код чужий. */
fun aquariumToken(text: String?): String? = text?.let { CODE.matchEntire(it.trim())?.groupValues?.get(1) }
