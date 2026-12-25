package ua.nure.aquastar.ui

import androidx.compose.material3.AlertDialog
import androidx.compose.material3.DatePicker
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.TimePicker
import androidx.compose.material3.rememberDatePickerState
import androidx.compose.material3.rememberTimePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.res.stringResource
import java.time.Instant
import java.time.LocalDate
import java.time.LocalTime
import java.time.ZoneOffset
import ua.nure.aquastar.R

/** Вибір дати, а потім часу в поясі профілю. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun TimeField(value: Instant, enabled: Boolean, onChange: (Instant) -> Unit) {
    val formats = LocalFormats.current
    val local = value.atZone(formats.zone)
    var picking by remember { mutableStateOf(false) }
    var date by remember { mutableStateOf<LocalDate?>(null) }

    OutlinedButton(enabled = enabled, onClick = { picking = true }) { Text(formats.time(value)) }

    if (picking) {
        // Календар рахує дати в UTC, тому пояс тут лише заважав би
        val state = rememberDatePickerState(local.toLocalDate().atStartOfDay(ZoneOffset.UTC).toInstant().toEpochMilli())
        DatePickerDialog(
            onDismissRequest = { picking = false },
            confirmButton = {
                TextButton(onClick = {
                    date = state.selectedDateMillis?.let { Instant.ofEpochMilli(it).atZone(ZoneOffset.UTC).toLocalDate() }
                    picking = false
                }) { Text(stringResource(R.string.next)) }
            },
            dismissButton = { TextButton(onClick = { picking = false }) { Text(stringResource(R.string.cancel)) } },
        ) { DatePicker(state) }
    }

    date?.let { day ->
        val state = rememberTimePickerState(local.hour, local.minute, is24Hour = true)
        AlertDialog(
            onDismissRequest = { date = null },
            confirmButton = {
                TextButton(onClick = {
                    onChange(day.atTime(LocalTime.of(state.hour, state.minute)).atZone(formats.zone).toInstant())
                    date = null
                }) { Text(stringResource(R.string.ok)) }
            },
            dismissButton = { TextButton(onClick = { date = null }) { Text(stringResource(R.string.cancel)) } },
            text = { TimePicker(state) },
        )
    }
}
