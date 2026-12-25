package ua.nure.aquastar.ui

import android.content.ClipData
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.selection.SelectionContainer
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.ClipEntry
import androidx.compose.ui.platform.LocalClipboard
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.input.KeyboardType
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.data.ApiException
import ua.nure.aquastar.data.DeviceDto
import ua.nure.aquastar.data.DeviceInterval
import ua.nure.aquastar.data.DeviceNew
import ua.nure.aquastar.data.LatestReading
import ua.nure.aquastar.data.Repository
import ua.nure.aquastar.data.instant
import ua.nure.aquastar.logic.Metric

/** device = null - в акваріума ще немає вузла. */
data class DeviceDetails(val device: DeviceDto?, val latest: List<LatestReading>)

class DeviceModel(private val repository: Repository, private val aquariumId: Long) : LoadViewModel<DeviceDetails>() {
    val key = MutableStateFlow<String?>(null)
    val result = MutableStateFlow<Result<Unit>?>(null)
    val busy = MutableStateFlow(false)

    override suspend fun load(): DeviceDetails {
        repository.restoreInterval()
        return repository.call {
            val id = overview().find { it.id == aquariumId }?.device?.id ?: return@call DeviceDetails(null, emptyList())
            DeviceDetails(device(id), latest(id))
        }
    }

    fun create(name: String) = act { key.value = repository.call { createDevice(DeviceNew(aquariumId, name)) }.apiKey }

    fun setInterval(deviceId: Long, seconds: Int) = act { repository.call { setInterval(deviceId, DeviceInterval(seconds)) } }

    private fun act(request: suspend () -> Unit) {
        if (!busy.compareAndSet(expect = false, update = true)) return
        viewModelScope.launch {
            result.value = try {
                request()
                Result.success(Unit)
            } catch (e: ApiException) {
                Result.failure(e)
            } finally {
                busy.value = false
            }
            refresh()
        }
    }
}

@Composable
fun DeviceScreen(app: App, aquariumId: Long, onBack: () -> Unit, onCalibrate: (Long) -> Unit) {
    val model = viewModel { DeviceModel(app.repository, aquariumId) }
    val key by model.key.collectAsStateWithLifecycle()
    val result by model.result.collectAsStateWithLifecycle()
    Screen(stringResource(R.string.device), onBack) {
        LoadedColumn(model, seconds = 5) { details ->
            (result?.exceptionOrNull() as? ApiException)?.let { Message(LocalContext.current.describe(it), Tone.DANGER) }
            val device = details.device
            if (device == null) {
                NewDevice(model)
            } else {
                if (result?.isSuccess == true) Message(stringResource(R.string.saved), Tone.SUCCESS)
                DeviceInfo(app, device)
                Interval(model, device)
                RawReadings(app, details.latest)
                Button(onClick = { onCalibrate(device.id) }, Modifier.fillMaxWidth()) { Text(stringResource(R.string.calibration)) }
            }
        }
    }
    key?.let { KeyDialog(it) { model.key.value = null } }
}

@Composable
private fun NewDevice(model: DeviceModel) {
    val busy by model.busy.collectAsStateWithLifecycle()
    var name by rememberSaveable { mutableStateOf("ESP32") }
    Section {
        Text(stringResource(R.string.device_none))
        OutlinedTextField(
            name, { name = it.take(100) }, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.device_name)) }, singleLine = true,
        )
        Button(enabled = !busy && name.isNotBlank(), onClick = { model.create(name.trim()) }) { Text(stringResource(R.string.device_create)) }
    }
}

@Composable
private fun DeviceInfo(app: App, device: DeviceDto) = Section(device.name) {
    if (!device.isActive) Message(stringResource(R.string.device_revoked), Tone.WARNING)
    val seen = device.lastSeenAt?.let(::instant)
    val formats = LocalFormats.current
    if (seen == null) Muted(stringResource(R.string.device_never))
    else Muted(stringResource(R.string.device_seen, "${formats.time(seen)} (${formats.agoText(seen, app.repository.serverNow())})"))
    device.firmwareVersion?.let { Muted(stringResource(R.string.device_firmware, it)) }
}

@Composable
private fun Interval(model: DeviceModel, device: DeviceDto) = Section {
    val busy by model.busy.collectAsStateWithLifecycle()
    var text by rememberSaveable(device.intervalS) { mutableStateOf(device.intervalS.toString()) }
    val seconds = text.toIntOrNull()?.takeIf { it in 10..3600 }
    OutlinedTextField(
        text, { text = it.filter(Char::isDigit).take(4) }, Modifier.fillMaxWidth(),
        label = { Text(stringResource(R.string.device_interval)) },
        supportingText = { Text(stringResource(R.string.device_interval_hint)) },
        isError = seconds == null, singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
    )
    Button(
        enabled = !busy && seconds != null && seconds != device.intervalS,
        onClick = { if (seconds != null) model.setInterval(device.id, seconds) },
    ) { Text(stringResource(R.string.save)) }
}

@Composable
private fun RawReadings(app: App, latest: List<LatestReading>) = Section(stringResource(R.string.device_raw)) {
    val formats = LocalFormats.current
    if (latest.isEmpty()) Muted(stringResource(R.string.no_readings))
    Metric.entries.forEach { metric ->
        val reading = latest.find { it.metric == metric.key } ?: return@forEach
        Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween) {
            Text(stringResource(metricName(metric)))
            Text(formats.number(reading.rawValue, 3))
        }
        Muted(formats.agoText(instant(reading.measuredAt), app.repository.serverNow()))
    }
}

@Composable
private fun KeyDialog(key: String, onClose: () -> Unit) {
    val clipboard = LocalClipboard.current
    val scope = rememberCoroutineScope()
    var copied by remember { mutableStateOf(false) }
    AlertDialog(
        onDismissRequest = {}, // закривається лише кнопкою: ключ більше не побачити
        title = { Text(stringResource(R.string.device_key)) },
        text = {
            Section {
                Text(stringResource(R.string.device_key_text))
                SelectionContainer { Text(key, fontFamily = FontFamily.Monospace) }
                if (copied) Muted(stringResource(R.string.copied))
            }
        },
        confirmButton = {
            TextButton(onClick = {
                scope.launch {
                    clipboard.setClipEntry(ClipEntry(ClipData.newPlainText("AquaStar", key)))
                    copied = true
                }
            }) { Text(stringResource(R.string.copy)) }
        },
        dismissButton = { TextButton(onClick = onClose) { Text(stringResource(R.string.close)) } },
    )
}
