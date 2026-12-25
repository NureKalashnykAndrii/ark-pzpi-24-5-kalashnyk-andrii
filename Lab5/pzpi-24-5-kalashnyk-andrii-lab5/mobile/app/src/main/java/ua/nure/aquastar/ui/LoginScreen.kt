package ua.nure.aquastar.ui

import android.content.Context
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.text.input.rememberTextFieldState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedSecureTextField
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.data.ApiException
import ua.nure.aquastar.logic.ServerAddress

@Composable
fun LoginScreen(app: App) {
    val saved = remember { app.settings.value }
    var server by rememberSaveable { mutableStateOf(saved.server) }
    var email by rememberSaveable { mutableStateOf(saved.email) }
    val password = rememberTextFieldState()
    var message by remember { mutableStateOf<Pair<String, Tone>?>(null) }
    var busy by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    val checked = stringResource(R.string.login_check_ok)

    fun withServer(action: suspend (String) -> Unit) {
        val url = when (val address = ServerAddress.parse(server)) {
            is ServerAddress.Valid -> address.url
            else -> {
                message = context.explain(address) to Tone.DANGER
                return
            }
        }
        busy = true
        message = null
        scope.launch {
            try {
                action(url)
            } catch (e: ApiException) {
                message = context.describe(e) to Tone.DANGER
            } finally {
                busy = false
            }
        }
    }

    Surface(Modifier.fillMaxSize()) {
        Column(
            Modifier.safeDrawingPadding().verticalScroll(rememberScrollState()).padding(24.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(stringResource(R.string.app_name), style = MaterialTheme.typography.headlineMedium)
            Muted(stringResource(R.string.login_subtitle))
            Field(server, { server = it }, R.string.login_server, KeyboardType.Uri)
            OutlinedButton(
                enabled = !busy,
                onClick = {
                    withServer {
                        app.repository.check(it)
                        message = checked to Tone.SUCCESS
                    }
                },
            ) { Text(stringResource(R.string.login_check)) }
            Field(email, { email = it }, R.string.login_email, KeyboardType.Email)
            OutlinedSecureTextField(
                password, Modifier.fillMaxWidth(), label = { Text(stringResource(R.string.login_password)) },
            )
            message?.let { (text, tone) -> Message(text, tone) }
            Button(
                modifier = Modifier.fillMaxWidth(),
                enabled = !busy && email.isNotBlank() && password.text.isNotEmpty(),
                onClick = { withServer { app.repository.login(it, email.trim(), password.text.toString()) } },
            ) { Text(stringResource(R.string.login_submit)) }
            Muted(stringResource(R.string.login_register_hint))
        }
    }
}

private fun Context.explain(address: ServerAddress): String =
    getString(if (address == ServerAddress.InsecureHttp) R.string.server_insecure else R.string.server_malformed)

@Composable
private fun Field(value: String, onChange: (String) -> Unit, label: Int, type: KeyboardType) {
    OutlinedTextField(
        value, onChange, Modifier.fillMaxWidth(),
        label = { Text(stringResource(label)) },
        singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = type, autoCorrectEnabled = false),
    )
}
