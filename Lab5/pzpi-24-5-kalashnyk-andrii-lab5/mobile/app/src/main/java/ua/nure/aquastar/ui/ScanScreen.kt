package ua.nure.aquastar.ui

import android.Manifest
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.core.CameraSelector
import androidx.camera.core.ExperimentalGetImage
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.ImageProxy
import androidx.camera.view.LifecycleCameraController
import androidx.camera.view.PreviewView
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.ContextCompat
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.google.mlkit.vision.barcode.BarcodeScanner
import com.google.mlkit.vision.barcode.BarcodeScannerOptions
import com.google.mlkit.vision.barcode.BarcodeScanning
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.common.InputImage
import kotlinx.coroutines.launch
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.data.ApiException
import ua.nure.aquastar.logic.aquariumToken

@Composable
fun ScanScreen(app: App, onBack: () -> Unit, onFound: (Long) -> Unit) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    val foreign = stringResource(R.string.scan_foreign)
    val unknown = stringResource(R.string.scan_unknown)
    var granted by remember { mutableStateOf(hasCamera(context)) }
    var denied by remember { mutableStateOf(false) }
    var problem by remember { mutableStateOf<String?>(null) }
    var busy by remember { mutableStateOf(false) }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {
        granted = it
        denied = !it
    }
    LaunchedEffect(Unit) { if (!granted) permission.launch(Manifest.permission.CAMERA) }

    fun onCode(text: String) {
        if (busy || problem != null) return // камера бачить той самий код багато разів за секунду
        val token = aquariumToken(text)
        if (token == null) {
            problem = foreign
            return
        }
        busy = true
        scope.launch {
            try {
                onFound(app.repository.call { byQr(token) }.id)
            } catch (e: ApiException) {
                problem = if (e.status == 404) unknown else context.describe(e)
            } finally {
                busy = false
            }
        }
    }

    Screen(stringResource(R.string.scan), onBack) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            when {
                problem != null -> {
                    Message(problem.orEmpty(), Tone.DANGER)
                    Button(onClick = { problem = null }) { Text(stringResource(R.string.scan_again)) }
                }
                granted -> {
                    Text(stringResource(R.string.scan_hint))
                    CameraPreview(Modifier.fillMaxSize(), ::onCode)
                }
                denied -> {
                    Message(stringResource(R.string.camera_denied), Tone.WARNING)
                    Button(onClick = { permission.launch(Manifest.permission.CAMERA) }) { Text(stringResource(R.string.scan_allow)) }
                }
            }
        }
    }
}

fun hasCamera(context: android.content.Context): Boolean =
    ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == android.content.pm.PackageManager.PERMISSION_GRANTED

@Composable
private fun CameraPreview(modifier: Modifier, onCode: (String) -> Unit) {
    val context = LocalContext.current
    val owner = LocalLifecycleOwner.current
    val controller = remember { LifecycleCameraController(context) }
    DisposableEffect(owner) {
        val scanner = BarcodeScanning.getClient(BarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build())
        controller.cameraSelector = CameraSelector.DEFAULT_BACK_CAMERA
        controller.imageAnalysisBackpressureStrategy = ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST
        controller.setImageAnalysisAnalyzer(ContextCompat.getMainExecutor(context)) { read(it, scanner, onCode) }
        controller.bindToLifecycle(owner)
        onDispose {
            controller.unbind()
            scanner.close()
        }
    }
    AndroidView({ PreviewView(it).apply { this.controller = controller } }, modifier.fillMaxWidth())
}

@androidx.annotation.OptIn(ExperimentalGetImage::class)
private fun read(proxy: ImageProxy, scanner: BarcodeScanner, onCode: (String) -> Unit) {
    val image = proxy.image ?: return proxy.close()
    scanner.process(InputImage.fromMediaImage(image, proxy.imageInfo.rotationDegrees))
        .addOnSuccessListener { codes -> codes.firstNotNullOfOrNull { it.rawValue }?.let(onCode) }
        .addOnCompleteListener { proxy.close() } // без цього камера не віддасть наступний кадр
}
