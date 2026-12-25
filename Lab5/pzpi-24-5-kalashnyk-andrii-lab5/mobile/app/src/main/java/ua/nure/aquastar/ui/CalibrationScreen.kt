package ua.nure.aquastar.ui

import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.data.ApiException
import ua.nure.aquastar.data.CalibrationNew
import ua.nure.aquastar.data.DeviceInterval
import ua.nure.aquastar.data.LatestReading
import ua.nure.aquastar.data.PendingInterval
import ua.nure.aquastar.data.instant
import ua.nure.aquastar.logic.PhCalibration

private const val FAST_INTERVAL = 10

data class CalibrationState(
    val steps: PhCalibration,
    val previousInterval: Int? = null,
    val busy: Boolean = false,
    val error: ApiException? = null,
    val done: Boolean = false,
)

class CalibrationModel(private val app: App, private val deviceId: Long) : LoadViewModel<List<LatestReading>>() {
    private val repository = app.repository
    val calibration = MutableStateFlow(CalibrationState(PhCalibration(repository.serverNow())))

    override suspend fun load() = repository.call { latest(deviceId) }

    fun capture(raw: Double) = calibration.update { it.copy(steps = it.steps.capture(raw, repository.serverNow())) }

    fun restart() = calibration.update { it.copy(steps = PhCalibration(repository.serverNow()), error = null) }

    fun measureFast() = act {
        val interval = repository.call { device(deviceId) }.intervalS
        if (interval > FAST_INTERVAL) {
            // Запам'ятовуємо до зміни: якщо застосунок закриють, інтервал повернеться наступного разу
            repository.settings.setPendingInterval(PendingInterval(deviceId, interval))
            repository.call { setInterval(deviceId, DeviceInterval(FAST_INTERVAL)) }
        }
        calibration.update { it.copy(previousInterval = interval) }
    }

    fun save() = act {
        val steps = calibration.value.steps
        val body = CalibrationNew("ph", PhCalibration.REF7, steps.raw7 ?: return@act, PhCalibration.REF4, steps.raw4 ?: return@act)
        repository.call { calibrate(deviceId, body) }
        calibration.update { it.copy(done = true) }
        repository.restoreInterval()
    }

    private fun act(request: suspend () -> Unit) {
        if (calibration.value.busy) return
        calibration.update { it.copy(busy = true, error = null) }
        viewModelScope.launch {
            try {
                request()
            } catch (e: ApiException) {
                calibration.update { it.copy(error = e) }
            } finally {
                calibration.update { it.copy(busy = false) }
            }
        }
    }

    override fun onCleared() {
        // Екран закрито: повертаємо інтервал у спільній області, бо власна вже скасована
        app.scope.launch { repository.restoreInterval() }
    }
}

@Composable
fun CalibrationScreen(app: App, deviceId: Long, onBack: () -> Unit) {
    val model = viewModel { CalibrationModel(app, deviceId) }
    val state by model.calibration.collectAsStateWithLifecycle()
    Screen(stringResource(R.string.calibration), onBack) {
        LoadedColumn(model, seconds = 3) { latest ->
            state.error?.let { Message(LocalContext.current.describe(it), Tone.DANGER) }
            if (state.done) {
                Message(stringResource(R.string.calibration_done), Tone.SUCCESS)
                Button(onClick = onBack) { Text(stringResource(R.string.close)) }
                return@LoadedColumn
            }
            Muted(stringResource(R.string.calibration_step, state.steps.step.ordinal + 1))
            if (state.steps.step == PhCalibration.Step.RESULT) Result(state, model)
            else Capture(app, state, latest.find { it.metric == "ph" }, model)
            if (state.steps.raw7 != null) TextButton(onClick = model::restart) { Text(stringResource(R.string.calibration_restart)) }
        }
    }
}

@Composable
private fun Capture(app: App, state: CalibrationState, reading: LatestReading?, model: CalibrationModel) {
    val formats = LocalFormats.current
    val first = state.steps.step == PhCalibration.Step.PH7
    val raw = state.steps.usable(reading)
    Section {
        Text(stringResource(R.string.calibration_dip, formats.number(if (first) PhCalibration.REF7 else PhCalibration.REF4, 2)))
        if (raw == null || reading == null) {
            Muted(stringResource(R.string.calibration_wait))
        } else {
            Text(stringResource(R.string.calibration_raw, formats.number(raw, 3)), style = MaterialTheme.typography.headlineSmall)
            Muted(stringResource(R.string.measured, formats.agoText(instant(reading.measuredAt), app.repository.serverNow())))
            if (state.steps.tooClose(raw)) Message(stringResource(R.string.calibration_close), Tone.WARNING)
        }
        Button(
            enabled = raw != null && !state.steps.tooClose(raw), modifier = Modifier.fillMaxWidth(),
            onClick = { if (raw != null) model.capture(raw) },
        ) { Text(stringResource(R.string.calibration_capture)) }
        val previous = state.previousInterval
        if (previous != null) Muted(stringResource(R.string.calibration_fast_on, previous))
        else OutlinedButton(enabled = !state.busy, onClick = model::measureFast) { Text(stringResource(R.string.calibration_fast)) }
    }
}

@Composable
private fun Result(state: CalibrationState, model: CalibrationModel) {
    val formats = LocalFormats.current
    val (slope, offset) = state.steps.coefficients() ?: return
    Section {
        Text("pH ${formats.number(PhCalibration.REF7, 2)} → ${formats.number(state.steps.raw7, 3)}")
        Text("pH ${formats.number(PhCalibration.REF4, 2)} → ${formats.number(state.steps.raw4, 3)}")
        Text(stringResource(R.string.calibration_slope, formats.number(slope, 4)))
        Text(stringResource(R.string.calibration_offset, formats.number(offset, 3)))
        Button(enabled = !state.busy, onClick = model::save, modifier = Modifier.fillMaxWidth()) { Text(stringResource(R.string.save)) }
    }
}
