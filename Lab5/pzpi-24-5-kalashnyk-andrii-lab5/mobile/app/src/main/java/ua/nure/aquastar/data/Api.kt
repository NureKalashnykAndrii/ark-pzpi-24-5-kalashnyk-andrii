package ua.nure.aquastar.data

import okhttp3.MultipartBody
import retrofit2.http.Body
import retrofit2.http.Field
import retrofit2.http.FormUrlEncoded
import retrofit2.http.GET
import retrofit2.http.Multipart
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query

/** Серверний API: лише адреси, потрібні телефону. */
interface Api {
    @GET("api/health")
    suspend fun health(): HealthDto

    @FormUrlEncoded
    @POST("api/auth/login")
    suspend fun login(@Field("username") email: String, @Field("password") password: String): TokenDto

    @GET("api/users/me")
    suspend fun me(): UserDto

    @PUT("api/users/me")
    suspend fun setLocale(@Body body: LocaleUpdate): UserDto

    @GET("api/aquariums/overview")
    suspend fun overview(): List<AquariumDto>

    @GET("api/aquariums/by-qr/{token}")
    suspend fun byQr(@Path("token") token: String): IdDto

    @GET("api/aquariums/{id}/maintenance")
    suspend fun maintenance(@Path("id") aquariumId: Long, @Query("limit") limit: Int): List<MaintenanceDto>

    @POST("api/aquariums/{id}/maintenance")
    suspend fun addMaintenance(@Path("id") aquariumId: Long, @Body body: MaintenanceNew): MaintenanceDto

    @Multipart
    @POST("api/maintenance/{id}/photo")
    suspend fun addPhoto(@Path("id") maintenanceId: Long, @Part file: MultipartBody.Part): MaintenanceDto

    @GET("api/events")
    suspend fun events(@Query("status") status: String?, @Query("limit") limit: Int = 200): List<EventDto>

    @POST("api/events/{id}/acknowledge")
    suspend fun acknowledge(@Path("id") eventId: Long): IdDto

    @POST("api/events/{id}/resolve")
    suspend fun resolve(@Path("id") eventId: Long): IdDto

    @POST("api/devices")
    suspend fun createDevice(@Body body: DeviceNew): DeviceCreated

    @GET("api/devices/{id}")
    suspend fun device(@Path("id") deviceId: Long): DeviceDto

    @PUT("api/devices/{id}")
    suspend fun setInterval(@Path("id") deviceId: Long, @Body body: DeviceInterval): DeviceDto

    @GET("api/devices/{id}/latest")
    suspend fun latest(@Path("id") deviceId: Long): List<LatestReading>

    @POST("api/devices/{id}/calibrations")
    suspend fun calibrate(@Path("id") deviceId: Long, @Body body: CalibrationNew): CalibrationDto
}
