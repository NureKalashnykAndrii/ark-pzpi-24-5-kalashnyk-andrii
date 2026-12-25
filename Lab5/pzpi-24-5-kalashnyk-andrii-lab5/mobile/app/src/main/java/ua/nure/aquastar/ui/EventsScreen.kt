package ua.nure.aquastar.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.launch
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.data.ApiException
import ua.nure.aquastar.data.EventDto
import ua.nure.aquastar.data.Repository
import ua.nure.aquastar.data.instant
import ua.nure.aquastar.logic.Metric

class EventsModel(private val repository: Repository) : LoadViewModel<List<EventDto>>() {
    override suspend fun load() = repository.call { events(status = null, limit = 100) }
}

/** Підтвердження й усунення: спільні для списку подій і картки акваріума. */
class EventActions(private val repository: Repository) : ViewModel() {
    val busy = MutableStateFlow(false)
    val error = MutableStateFlow<ApiException?>(null)

    fun acknowledge(event: EventDto, done: () -> Unit) = act(done) { repository.call { acknowledge(event.id) } }

    fun resolve(event: EventDto, done: () -> Unit) = act(done) { repository.call { resolve(event.id) } }

    private fun act(done: () -> Unit, request: suspend () -> Unit) {
        if (!busy.compareAndSet(expect = false, update = true)) return
        viewModelScope.launch {
            error.value = null
            try {
                request()
            } catch (e: ApiException) {
                error.value = e
            } finally {
                busy.value = false
            }
            done() // і після відмови: подію могли змінити у вебклієнті
        }
    }
}

@Composable
fun EventsScreen(app: App) {
    val model = viewModel { EventsModel(app.repository) }
    val actions = viewModel { EventActions(app.repository) }
    Screen(stringResource(R.string.tab_events)) {
        LoadedColumn(model) { events ->
            EventError(actions)
            if (events.isEmpty()) EmptyText(stringResource(R.string.events_empty))
            events.forEach { event -> Section { EventRow(event, actions, model::refresh) } }
        }
    }
}

@Composable
fun EventError(actions: EventActions) {
    val error by actions.error.collectAsStateWithLifecycle()
    error?.let { Message(LocalContext.current.describe(it), Tone.DANGER) }
}

@Composable
fun EventRow(event: EventDto, actions: EventActions, refresh: () -> Unit, showAquarium: Boolean = true) {
    val busy by actions.busy.collectAsStateWithLifecycle()
    Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween, Alignment.CenterVertically) {
        Text(stringResource(eventName(event.type)), Modifier.weight(1f), fontWeight = FontWeight.SemiBold)
        when (event.status) {
            "active" -> Badge(stringResource(R.string.event_active), R.drawable.ic_warning, Tone.DANGER)
            "acknowledged" -> Badge(stringResource(R.string.event_acknowledged), R.drawable.ic_eye, Tone.WARNING)
            else -> Badge(stringResource(R.string.event_resolved), R.drawable.ic_check, Tone.SUCCESS)
        }
    }
    if (showAquarium) Text(event.aquariumName)
    Metric.of(event.metric)?.let {
        Text(stringResource(R.string.event_value, stringResource(metricName(it)), LocalFormats.current.metric(it, event.value)))
    }
    Muted(LocalFormats.current.time(instant(event.createdAt)))
    if (event.status != "resolved") Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (event.status == "active") OutlinedButton(enabled = !busy, onClick = { actions.acknowledge(event, refresh) }) {
            Text(stringResource(R.string.event_acknowledge))
        }
        OutlinedButton(enabled = !busy, onClick = { actions.resolve(event, refresh) }) { Text(stringResource(R.string.event_resolve)) }
    }
}
