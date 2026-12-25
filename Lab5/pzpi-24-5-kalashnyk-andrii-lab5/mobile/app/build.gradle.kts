plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.plugin.compose")
    id("org.jetbrains.kotlin.plugin.serialization")
}

android {
    namespace = "ua.nure.aquastar"
    compileSdk = 37
    buildToolsVersion = "36.0.0"

    defaultConfig {
        applicationId = "ua.nure.aquastar"
        minSdk = 26
        targetSdk = 37
        versionCode = 1
        versionName = "1.0.0"
    }

    androidResources {
        localeFilters += listOf("uk", "en")
    }

    buildFeatures {
        compose = true
    }

    // Мову вибирають у застосунку, тому обидві мають бути в пакеті
    bundle {
        language {
            enableSplit = false
        }
    }

    lint {
        // Власний сервер у домашній мережі: http і сертифікати користувача дозволено свідомо (див. ServerAddress);
        // служба стеження тримає процесор увімкненим, доки її не вимкнуть
        disable += listOf("AcceptsUserCertificates", "InsecureBaseConfiguration", "WakelockTimeout")
        // Без суфікса v26 збирач не знаходить адаптивний значок
        disable += "ObsoleteSdkInt"
        // До Android 12 копіювання даних вимикає allowBackup, новіші версії читають dataExtractionRules
        disable += "DataExtractionRules"
        // Новіші Compose і Coil потребують SDK 37.1
        disable += listOf("GradleDependency", "NewerVersionAvailable")
        warningsAsErrors = true
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }
}

dependencies {
    implementation(platform("androidx.compose:compose-bom:2026.09.00"))
    implementation("androidx.compose.material3:material3")
    implementation("androidx.activity:activity-compose:1.13.1")
    implementation("androidx.core:core-ktx:1.20.0")
    implementation("androidx.navigation:navigation-compose:2.10.2")
    implementation("androidx.lifecycle:lifecycle-viewmodel-compose:2.11.1")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:2.11.1")
    implementation("androidx.lifecycle:lifecycle-service:2.11.1")
    implementation("androidx.datastore:datastore-preferences:1.3.0")
    implementation("androidx.exifinterface:exifinterface:1.4.2")

    implementation("com.squareup.retrofit2:retrofit:3.0.0")
    implementation("com.squareup.retrofit2:converter-kotlinx-serialization:3.0.0")
    implementation("com.squareup.okhttp3:okhttp:5.5.1")
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.13.0")
    implementation("org.jetbrains.kotlinx:kotlinx-coroutines-android:1.11.0")
    implementation("io.coil-kt.coil3:coil-compose:3.6.3")
    implementation("io.coil-kt.coil3:coil-network-okhttp:3.6.3")

    implementation("androidx.camera:camera-camera2:1.7.0")
    implementation("androidx.camera:camera-lifecycle:1.7.0")
    implementation("androidx.camera:camera-view:1.7.0")
    // Модель розпізнавання вбудована в APK: Google Play не потрібен
    implementation("com.google.mlkit:barcode-scanning:17.3.0")

    testImplementation("junit:junit:4.13.2")
}
