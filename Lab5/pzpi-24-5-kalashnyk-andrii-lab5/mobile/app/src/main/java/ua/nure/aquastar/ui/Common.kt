package ua.nure.aquastar.ui

import android.annotation.SuppressLint
import android.icu.text.RelativeDateTimeFormatter
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TopAppBar
import androidx.compose.runtime.Composable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import java.time.Instant
import java.time.ZoneId
import java.util.Locale
import ua.nure.aquastar.R
import ua.nure.aquastar.logic.AgoUnit
import ua.nure.aquastar.logic.Formats
import ua.nure.aquastar.logic.Metric
import ua.nure.aquastar.logic.ago

val LocalFormats = staticCompositionLocalOf { Formats(Locale.forLanguageTag("uk"), ZoneId.of("Europe/Kyiv")) }

/** «3 хвилини тому» мовою застосунку. */
fun Formats.agoText(from: Instant, now: Instant): String {
    val (count, unit) = ago(from, now)
    val formatter = RelativeDateTimeFormatter.getInstance(locale)
    if (count == 0L) return formatter.format(RelativeDateTimeFormatter.Direction.PLAIN, RelativeDateTimeFormatter.AbsoluteUnit.NOW)
    val icuUnit = when (unit) {
        AgoUnit.SECOND -> RelativeDateTimeFormatter.RelativeUnit.SECONDS
        AgoUnit.MINUTE -> RelativeDateTimeFormatter.RelativeUnit.MINUTES
        AgoUnit.HOUR -> RelativeDateTimeFormatter.RelativeUnit.HOURS
        AgoUnit.DAY -> RelativeDateTimeFormatter.RelativeUnit.DAYS
    }
    return formatter.format(count.toDouble(), RelativeDateTimeFormatter.Direction.LAST, icuUnit)
}

/** Екран із заголовком і, якщо є куди, стрілкою «Назад». */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun Screen(
    title: String,
    onBack: (() -> Unit)? = null,
    actions: @Composable () -> Unit = {},
    content: @Composable () -> Unit,
) {
    Scaffold(
        topBar = {
            TopAppBar(
                title = { Text(title, maxLines = 1) },
                navigationIcon = {
                    if (onBack != null) IconButton(onClick = onBack) {
                        Icon(painterResource(R.drawable.ic_back), stringResource(R.string.back), Modifier.size(24.dp))
                    }
                },
                actions = { actions() },
            )
        },
    ) { padding ->
        // Клавіатура не має закривати поля
        Box(Modifier.padding(padding).consumeWindowInsets(padding).imePadding()) { content() }
    }
}

@Composable
fun Section(title: String? = null, @SuppressLint("ModifierParameter") modifier: Modifier = Modifier, content: @Composable ColumnScope.() -> Unit) {
    Card(modifier.fillMaxWidth(), colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surfaceContainer)) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            if (title != null) Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
            content()
        }
    }
}

/** Стан: колір завжди доповнено значком і словом. */
@Composable
fun Badge(text: String, icon: Int, tone: Tone) {
    val shape = RoundedCornerShape(50)
    Row(
        Modifier.background(tone.background, shape).border(1.dp, tone.color, shape).padding(horizontal = 10.dp, vertical = 3.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(5.dp),
    ) {
        Icon(painterResource(icon), null, Modifier.size(15.dp), tint = tone.color)
        Text(text, color = tone.color, style = MaterialTheme.typography.labelMedium)
    }
}

@Composable
fun Message(text: String, tone: Tone) {
    Text(
        text,
        Modifier.fillMaxWidth().background(tone.background, RoundedCornerShape(8.dp)).padding(12.dp),
        color = tone.color,
    )
}

@Composable
fun Muted(text: String) = Text(text, color = Tone.MUTED.color, style = MaterialTheme.typography.bodyMedium)

@Composable
fun StateBadge(state: String) = when (state) {
    "leak" -> Badge(stringResource(R.string.state_leak), R.drawable.ic_outline_drop, Tone.DANGER)
    "fault" -> Badge(stringResource(R.string.state_fault), R.drawable.ic_cross, Tone.DANGER)
    "deviation" -> Badge(stringResource(R.string.state_deviation), R.drawable.ic_warning, Tone.WARNING)
    "offline" -> Badge(stringResource(R.string.state_offline), R.drawable.ic_offline, Tone.MUTED)
    "no_device" -> Badge(stringResource(R.string.state_no_device), R.drawable.ic_dash, Tone.MUTED)
    else -> Badge(stringResource(R.string.state_normal), R.drawable.ic_check, Tone.SUCCESS)
}

fun metricName(metric: Metric): Int = when (metric) {
    Metric.TEMPERATURE -> R.string.metric_temperature
    Metric.PH -> R.string.metric_ph
    Metric.LEVEL -> R.string.metric_level
}

fun eventName(type: String): Int = when (type) {
    "leak" -> R.string.event_leak
    "sensor_fault" -> R.string.event_sensor_fault
    else -> R.string.event_out_of_range
}

fun maintenanceName(type: String): Int = when (type) {
    "water_change" -> R.string.maintenance_water_change
    "filter_cleaning" -> R.string.maintenance_filter_cleaning
    else -> R.string.maintenance_other
}
