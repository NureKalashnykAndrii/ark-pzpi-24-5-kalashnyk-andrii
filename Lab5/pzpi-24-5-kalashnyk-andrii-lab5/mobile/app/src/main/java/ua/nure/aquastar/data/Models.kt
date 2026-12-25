package ua.nure.aquastar.data

import java.time.Instant
import java.time.OffsetDateTime
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** Час із відповіді сервера (ISO 8601 зі зсувом). */
fun instant(iso: String): Instant = OffsetDateTime.parse(iso).toInstant()

@Serializable
data class TokenDto(@SerialName("access_token") val accessToken: String)

@Serializable
data class HealthDto(val status: String)

@Serializable
data class UserDto(
    val email: String,
    @SerialName("full_name") val fullName: String,
    val locale: String,
    val timezone: String,
)

@Serializable
data class LocaleUpdate(val locale: String)

@Serializable
data class LimitsDto(
    @SerialName("temp_min") val tempMin: Double,
    @SerialName("temp_max") val tempMax: Double,
    @SerialName("ph_min") val phMin: Double,
    @SerialName("ph_max") val phMax: Double,
    @SerialName("level_min") val levelMin: Double,
    @SerialName("level_max") val levelMax: Double,
)

@Serializable
data class ReadingDto(
    val value: Double,
    @SerialName("raw_value") val rawValue: Double?,
    val quality: String,
    @SerialName("measured_at") val measuredAt: String,
)

@Serializable
data class OverviewDevice(
    val id: Long,
    val name: String,
    val online: Boolean,
    @SerialName("last_seen_at") val lastSeenAt: String?,
    @SerialName("interval_s") val intervalS: Int,
)

@Serializable
data class AquariumDto(
    val id: Long,
    val name: String,
    @SerialName("volume_l") val volumeL: Double,
    @SerialName("water_type") val waterType: String,
    @SerialName("photo_path") val photoPath: String?,
    val limits: LimitsDto?,
    val device: OverviewDevice?,
    val readings: Map<String, ReadingDto>,
    @SerialName("open_events") val openEvents: Int,
    val state: String,
)

@Serializable
data class IdDto(val id: Long)

@Serializable
data class EventDto(
    val id: Long,
    val type: String,
    val status: String,
    @SerialName("created_at") val createdAt: String,
    @SerialName("last_notified_at") val lastNotifiedAt: String?,
    val metric: String,
    val value: Double,
    @SerialName("aquarium_id") val aquariumId: Long,
    @SerialName("aquarium_name") val aquariumName: String,
)

@Serializable
data class MaintenanceDto(
    val id: Long,
    val type: String,
    @SerialName("performed_at") val performedAt: String,
    val note: String?,
    @SerialName("photo_path") val photoPath: String?,
)

@Serializable
data class MaintenanceNew(
    val type: String,
    @SerialName("performed_at") val performedAt: String,
    val note: String?,
)

@Serializable
data class DeviceDto(
    val id: Long,
    val name: String,
    @SerialName("firmware_version") val firmwareVersion: String?,
    @SerialName("interval_s") val intervalS: Int,
    @SerialName("last_seen_at") val lastSeenAt: String?,
    @SerialName("is_active") val isActive: Boolean,
)

@Serializable
data class DeviceNew(@SerialName("aquarium_id") val aquariumId: Long, val name: String)

@Serializable
data class DeviceCreated(val id: Long, @SerialName("api_key") val apiKey: String)

@Serializable
data class DeviceInterval(@SerialName("interval_s") val intervalS: Int)

@Serializable
data class LatestReading(
    val metric: String,
    val value: Double,
    @SerialName("raw_value") val rawValue: Double?,
    @SerialName("measured_at") val measuredAt: String,
)

@Serializable
data class CalibrationNew(
    val metric: String,
    val ref1: Double,
    val raw1: Double,
    val ref2: Double,
    val raw2: Double,
)

@Serializable
data class CalibrationDto(val slope: Double, val offset: Double)
