package ua.nure.aquastar.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import coil3.compose.AsyncImage
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.data.AquariumDto
import ua.nure.aquastar.data.Repository
import ua.nure.aquastar.data.instant
import ua.nure.aquastar.logic.Metric

class AquariumsModel(private val repository: Repository) : LoadViewModel<List<AquariumDto>>() {
    override suspend fun load(): List<AquariumDto> {
        repository.restoreInterval() // якщо калібрування перервалося разом із застосунком
        return repository.call { overview() }
    }
}

@Composable
fun AquariumsScreen(app: App, onOpen: (Long) -> Unit, onScan: () -> Unit) {
    val model = viewModel { AquariumsModel(app.repository) }
    Screen(
        stringResource(R.string.tab_aquariums),
        actions = {
            IconButton(onClick = onScan) {
                Icon(painterResource(R.drawable.ic_qr), stringResource(R.string.scan), Modifier.size(24.dp))
            }
        },
    ) {
        LoadedColumn(model) { aquariums ->
            if (aquariums.isEmpty()) EmptyText(stringResource(R.string.aquariums_empty))
            aquariums.forEach { AquariumCard(app, it) { onOpen(it.id) } }
        }
    }
}

@Composable
private fun AquariumCard(app: App, aquarium: AquariumDto, onClick: () -> Unit) {
    Section(modifier = Modifier.clickable(onClick = onClick)) {
        Photo(app, aquarium.photoPath, aquarium.name)
        Row(Modifier.fillMaxWidth(), Arrangement.spacedBy(8.dp), Alignment.CenterVertically) {
            Text(aquarium.name, Modifier.weight(1f), style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            StateBadge(aquarium.state)
        }
        Row(Modifier.fillMaxWidth(), Arrangement.SpaceBetween) {
            Metric.entries.forEach { metric ->
                Column {
                    Text(stringResource(metricName(metric)), style = MaterialTheme.typography.labelMedium, color = Tone.MUTED.color)
                    ReadingValue(aquarium, metric)
                }
            }
        }
        DeviceLine(app, aquarium)
        if (aquarium.openEvents > 0) Text(stringResource(R.string.open_events, aquarium.openEvents))
    }
}

/** Фото з сервера; без фото не займає місця. */
@Composable
fun Photo(app: App, path: String?, description: String) {
    if (path == null) return
    val settings by app.settings.collectAsStateWithLifecycle()
    AsyncImage(
        "${settings.server}/media/$path", description,
        Modifier.fillMaxWidth().height(160.dp).clip(RoundedCornerShape(8.dp)),
        contentScale = ContentScale.Crop,
    )
}

/** Значення параметра; вихід за межі позначено кольором і значком. */
@Composable
fun ReadingValue(aquarium: AquariumDto, metric: Metric) {
    val reading = aquarium.readings[metric.key]
    val outside = metric.isOutside(reading, aquarium.limits)
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(
            LocalFormats.current.metric(metric, reading?.value),
            color = if (outside) Tone.WARNING.color else MaterialTheme.colorScheme.onSurface,
            fontWeight = if (outside) FontWeight.Bold else FontWeight.Normal,
        )
        if (outside) Icon(
            painterResource(R.drawable.ic_warning), stringResource(R.string.outside), Modifier.size(16.dp), tint = Tone.WARNING.color,
        )
    }
}

@Composable
fun DeviceLine(app: App, aquarium: AquariumDto) {
    val device = aquarium.device ?: return Muted(stringResource(R.string.state_no_device))
    val seen = device.lastSeenAt ?: return Muted(stringResource(R.string.device_never))
    val online = stringResource(if (device.online) R.string.device_online else R.string.device_offline)
    val time = stringResource(R.string.device_seen, LocalFormats.current.agoText(instant(seen), app.repository.serverNow()))
    Muted("$online. $time")
}
