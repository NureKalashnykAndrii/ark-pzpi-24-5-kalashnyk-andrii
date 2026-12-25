package ua.nure.aquastar.logic

import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

/** Адреса сервера: https дозволено будь-який, http - лише в межах комп'ютера або приватної мережі. */
sealed interface ServerAddress {
    data class Valid(val url: String) : ServerAddress
    data object Malformed : ServerAddress
    data object InsecureHttp : ServerAddress

    companion object {
        const val DEFAULT = "http://localhost:8080"

        fun parse(input: String): ServerAddress {
            val text = input.trim()
            if ("://" !in text) {
                // Без схеми: для своєї мережі - http, для решти - https
                val http = parse("http://$text")
                return if (http == InsecureHttp) parse("https://$text") else http
            }
            // Перевіряє той самий розбір, яким далі користується мережева бібліотека
            val url = text.toHttpUrlOrNull() ?: return Malformed
            val extra = url.username.isNotEmpty() || url.password.isNotEmpty() ||
                url.encodedPath != "/" || url.query != null || url.fragment != null
            if (extra) return Malformed
            if (!url.isHttps && !isPrivateHost(url.host)) return InsecureHttp
            return Valid(url.toString().removeSuffix("/"))
        }

        /** localhost, 127.0.0.0/8, 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16. */
        fun isPrivateHost(host: String): Boolean {
            if (host == "localhost") return true
            val parts = host.split(".")
            if (parts.size != 4) return false
            val bytes = parts.map { part ->
                val number = part.toIntOrNull() ?: return false
                if (number !in 0..255 || number.toString() != part) return false
                number
            }
            return when (bytes[0]) {
                127, 10 -> true
                172 -> bytes[1] in 16..31
                192 -> bytes[1] == 168
                else -> false
            }
        }
    }
}
