package ua.nure.aquastar.data

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.net.Uri
import androidx.core.content.FileProvider
import androidx.core.graphics.scale
import androidx.exifinterface.media.ExifInterface
import java.io.ByteArrayOutputStream
import java.io.File
import java.io.IOException
import java.io.InputStream
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import ua.nure.aquastar.logic.fitInto

private const val MAX_SIDE = 1600

/** Порожній файл для знімка камери. Попередній знімок більше не потрібен. */
fun newPhotoUri(context: Context): Uri {
    val folder = File(context.cacheDir, "photos").apply { mkdirs() }
    folder.listFiles()?.forEach { it.delete() }
    val file = File(folder, "${System.currentTimeMillis()}.jpg")
    return FileProvider.getUriForFile(context, "ua.nure.aquastar.files", file)
}

/** Зменшує фото до 1600 px, повертає правильною стороною і стискає в JPEG. Координати зйомки не зберігаються. */
suspend fun readPhoto(context: Context, uri: Uri): ByteArray = withContext(Dispatchers.IO) {
    // null від read - не помилка: під час читання лише розмірів decodeStream завжди повертає null
    fun <T> open(read: (InputStream) -> T): T =
        (context.contentResolver.openInputStream(uri) ?: throw IOException("Файл фото недоступний")).use(read)

    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    open { BitmapFactory.decodeStream(it, null, bounds) }
    // Спершу грубе зменшення під час читання, щоб велике фото не зайняло всю пам'ять
    var sample = 1
    while (maxOf(bounds.outWidth, bounds.outHeight) / (sample * 2) >= MAX_SIDE) sample *= 2
    val options = BitmapFactory.Options().apply { inSampleSize = sample }
    val source = open { BitmapFactory.decodeStream(it, null, options) } ?: throw IOException("Файл не є фото")

    val (width, height) = fitInto(source.width, source.height, MAX_SIDE)
    val small = source.scale(width, height)
    val degrees = open { ExifInterface(it).rotationDegrees }
    val matrix = Matrix().apply { postRotate(degrees.toFloat()) }
    val upright = Bitmap.createBitmap(small, 0, 0, small.width, small.height, matrix, true)
    ByteArrayOutputStream().also { upright.compress(Bitmap.CompressFormat.JPEG, 85, it) }.toByteArray()
}
