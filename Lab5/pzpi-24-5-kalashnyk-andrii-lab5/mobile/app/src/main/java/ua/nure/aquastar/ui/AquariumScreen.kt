package ua.nure.aquastar.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.data.AquariumDto
import ua.nure.aquastar.data.EventDto
import ua.nure.aquastar.data.MaintenanceDto
import ua.nure.aquastar.data.Repository
import ua.nure.aquastar.data.instant
import ua.nure.aquastar.logic.Metric

/** Усе для картки; aquarium = null, якщо акваріум уже видалено. */
data class AquariumDetails(val aquarium: AquariumDto?, val events: List<EventDto>, val maintenance: List<MaintenanceDto>)

class AquariumModel(private val repository: Repository, private val id: Long) : LoadViewModel<AquariumDetails>() {
    override suspend fun load(): AquariumDetails = repository.call {
        val aquarium = overview().find { it.id == id } ?: return@call AquariumDetails(null, emptyList(), emptyList())
        val open = if (aquarium.openEvents == 0) emptyList() else events("active") + events("acknowledged")
        AquariumDetails(aquarium, open.filter { it.aquariumId == id }, maintenance(id, 5))
    }
}

@Composable
fun AquariumScreen(app: App, id: Long, onBack: () -> Unit, onDevice: () -> Unit, onMaintenance: () -> Unit) {
    val model = viewModel { AquariumModel(app.repository, id) }
    val actions = viewModel { EventActions(app.repository) }
    val state by model.state.collectAsStateWithLifecycle()
    Screen(state.data?.aquarium?.name.orEmpty(), onBack) {
        LoadedColumn(model) { details ->
            val aquarium = details.aquarium ?: return@LoadedColumn EmptyText(stringResource(R.string.aquarium_gone))
            Photo(app, aquarium.photoPath, aquarium.name)
            Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, Alignment.CenterVertically) {
                val water = stringResource(if (aquarium.waterType == "marine") R.string.water_marine else R.string.water_fresh)
                Muted("$water, ${stringResource(R.string.volume, LocalFormats.current.number(aquarium.volumeL, 0))}")
                StateBadge(aquarium.state)
            }
            Readings(app, aquarium)
            if (details.events.isNotEmpty()) Section(stringResource(R.string.tab_events)) {
                EventError(actions)
                details.events.forEach { EventRow(it, actions, model::refresh, showAquarium = false) }
            }
            Section(stringResource(R.string.device)) {
                DeviceLine(app, aquarium)
                OutlinedButton(onClick = onDevice) { Text(stringResource(R.string.device_open)) }
            }
            Section(stringResource(R.string.maintenance)) {
                if (details.maintenance.isEmpty()) Muted(stringResource(R.string.maintenance_empty))
                details.maintenance.forEach { MaintenanceRow(app, it) }
                Button(onClick = onMaintenance) { Text(stringResource(R.string.maintenance_add)) }
            }
        }
    }
}

@Composable
private fun Readings(app: App, aquarium: AquariumDto) {
    val formats = LocalFormats.current
    Section(stringResource(R.string.readings)) {
        Metric.entries.forEach { metric ->
            val reading = aquarium.readings[metric.key]
            Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, Alignment.CenterVertically) {
                Column {
                    Text(stringResource(metricName(metric)))
                    aquarium.limits?.let { Muted(stringResource(R.string.limits, formats.limits(metric, it))) }
                }
                Column(horizontalAlignment = Alignment.End) {
                    ReadingValue(aquarium, metric)
                    when (reading?.quality) {
                        "suspect" -> Badge(stringResource(R.string.quality_suspect), R.drawable.ic_warning, Tone.WARNING)
                        "invalid" -> Badge(stringResource(R.string.quality_invalid), R.drawable.ic_cross, Tone.DANGER)
                    }
                }
            }
            HorizontalDivider()
        }
        Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween) {
            Text(stringResource(R.string.metric_leak))
            val leak = aquarium.readings["leak"]
            Text(if (leak == null) "—" else stringResource(if (leak.value != 0.0) R.string.leak_yes else R.string.leak_no))
        }
        if (aquarium.limits == null) Muted(stringResource(R.string.no_limits))
        val latest = aquarium.readings.values.maxOfOrNull { instant(it.measuredAt) }
        Muted(
            if (latest == null) stringResource(R.string.no_readings)
            else stringResource(R.string.measured, "${formats.time(latest)} (${formats.agoText(latest, app.repository.serverNow())})"),
        )
    }
}

@Composable
private fun MaintenanceRow(app: App, record: MaintenanceDto) {
    Text(stringResource(maintenanceName(record.type)), fontWeight = FontWeight.SemiBold)
    Muted(LocalFormats.current.time(instant(record.performedAt)))
    record.note?.takeIf { it.isNotBlank() }?.let { Text(it) }
    Photo(app, record.photoPath, stringResource(R.string.maintenance_photo))
    HorizontalDivider(Modifier.padding(vertical = 4.dp))
}
