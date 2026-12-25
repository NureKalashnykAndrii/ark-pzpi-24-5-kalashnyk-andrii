package ua.nure.aquastar.ui

import android.Manifest
import android.content.Intent
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.core.app.NotificationManagerCompat
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.launch
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.data.ApiException
import ua.nure.aquastar.data.LocaleUpdate
import ua.nure.aquastar.notify.WatchService

@Composable
fun SettingsScreen(app: App) {
    val settings by app.settings.collectAsStateWithLifecycle()
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    var error by remember { mutableStateOf<ApiException?>(null) }

    Screen(stringResource(R.string.tab_settings)) {
        Column(
            Modifier.verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            error?.let { Message(context.describe(it), Tone.DANGER) }
            Section(stringResource(R.string.settings_language)) {
                // Мова - частина профілю: вебклієнт теж перейде на неї
                listOf("uk" to "Українська", "en" to "English").forEach { (code, name) ->
                    Row(
                        Modifier.fillMaxWidth().selectable(settings.language == code, role = Role.RadioButton) {
                            scope.launch {
                                error = try {
                                    app.repository.settings.setUser(app.repository.call { setLocale(LocaleUpdate(code)) })
                                    null
                                } catch (e: ApiException) {
                                    e
                                }
                            }
                        },
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(settings.language == code, onClick = null, Modifier.padding(8.dp))
                        Text(name)
                    }
                }
            }
            WatchSwitch(app, settings.watch)
            Section(stringResource(R.string.settings_account)) {
                Text(settings.email)
                Muted(settings.server)
                OutlinedButton(onClick = {
                    context.stopService(Intent(context, WatchService::class.java))
                    app.scope.launch {
                        app.repository.restoreInterval()
                        app.repository.settings.signOut()
                    }
                }) { Text(stringResource(R.string.settings_logout)) }
            }
            val version = remember { context.packageManager.getPackageInfo(context.packageName, 0).versionName.orEmpty() }
            Muted(stringResource(R.string.settings_version, version))
        }
    }
}

@Composable
private fun WatchSwitch(app: App, on: Boolean) {
    val context = LocalContext.current
    val scope = rememberCoroutineScope()
    var denied by remember { mutableStateOf(false) }

    fun turn(value: Boolean) {
        scope.launch {
            app.repository.settings.setWatch(value)
            if (value) WatchService.start(context) else context.stopService(Intent(context, WatchService::class.java))
        }
    }

    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { allowed ->
        denied = !allowed
        if (allowed) turn(true)
    }
    Section {
        Row(
            Modifier.fillMaxWidth().toggleable(on, role = Role.Switch) { value ->
                val allowed = NotificationManagerCompat.from(context).areNotificationsEnabled()
                when {
                    !value || allowed -> {
                        denied = false
                        turn(value)
                    }
                    Build.VERSION.SDK_INT >= 33 -> permission.launch(Manifest.permission.POST_NOTIFICATIONS)
                    else -> denied = true
                }
            },
            Arrangement.SpaceBetween, Alignment.CenterVertically,
        ) {
            Text(stringResource(R.string.settings_watch), Modifier.weight(1f))
            Switch(on, onCheckedChange = null)
        }
        Muted(stringResource(R.string.settings_watch_hint))
        if (denied) Message(stringResource(R.string.settings_watch_denied), Tone.WARNING)
    }
}
