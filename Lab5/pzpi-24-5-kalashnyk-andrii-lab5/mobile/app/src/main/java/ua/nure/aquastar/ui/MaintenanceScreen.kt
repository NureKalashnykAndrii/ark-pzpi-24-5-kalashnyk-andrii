package ua.nure.aquastar.ui

import android.Manifest
import android.content.Context
import android.net.Uri
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.lifecycle.viewmodel.compose.viewModel
import coil3.compose.AsyncImage
import java.time.Instant
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.data.ApiException
import ua.nure.aquastar.data.MaintenanceNew
import ua.nure.aquastar.data.Repository
import ua.nure.aquastar.data.newPhotoUri
import ua.nure.aquastar.data.readPhoto

data class MaintenanceState(
    val type: String = "water_change",
    val time: Instant,
    val note: String = "",
    val photo: Uri? = null,
    val savedId: Long? = null,
    val busy: Boolean = false,
    val message: ((Context) -> String)? = null,
    val done: Boolean = false,
)

class MaintenanceModel(private val repository: Repository, private val aquariumId: Long) : ViewModel() {
    val state = MutableStateFlow(MaintenanceState(time = repository.serverNow()))

    fun change(edit: (MaintenanceState) -> MaintenanceState) = state.update(edit)

    fun save(context: Context) {
        val form = state.value
        if (form.busy) return
        state.value = form.copy(busy = true, message = null)
        viewModelScope.launch {
            // Фото читаємо до створення запису: якщо файл зіпсований, на сервері нічого не з'явиться
            val jpeg = try {
                form.photo?.let { readPhoto(context, it) }
            } catch (_: Exception) {
                return@launch fail { it.getString(R.string.photo_failed) }
            }
            try {
                // Після невдалого надсилання фото запис уже є: повторюємо лише фото
                val id = form.savedId ?: repository.call {
                    addMaintenance(aquariumId, MaintenanceNew(form.type, form.time.toString(), form.note.trim().ifEmpty { null })).id
                }
                state.update { it.copy(savedId = id) }
                if (jpeg != null) repository.addPhoto(id, jpeg)
                state.update { it.copy(busy = false, done = true) }
            } catch (e: ApiException) {
                val photoOnly = state.value.savedId != null
                fail { if (photoOnly) it.getString(R.string.photo_not_sent) else it.describe(e) }
            }
        }
    }

    private fun fail(message: (Context) -> String) = state.update { it.copy(busy = false, message = message) }
}

@Composable
fun MaintenanceScreen(app: App, aquariumId: Long, onBack: () -> Unit) {
    val model = viewModel { MaintenanceModel(app.repository, aquariumId) }
    val form by model.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    LaunchedEffect(form.done) { if (form.done) onBack() }

    Screen(stringResource(R.string.maintenance_add), onBack) {
        Column(
            Modifier.verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            // Після збереження самого запису змінити можна лише фото
            val editable = form.savedId == null
            Section(stringResource(R.string.maintenance_type)) {
                listOf("water_change", "filter_cleaning", "other").forEach { type ->
                    Row(
                        Modifier.fillMaxWidth().selectable(form.type == type, editable, Role.RadioButton) { model.change { it.copy(type = type) } },
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        RadioButton(form.type == type, onClick = null, Modifier.padding(8.dp), enabled = editable)
                        Text(stringResource(maintenanceName(type)))
                    }
                }
            }
            Section(stringResource(R.string.maintenance_time)) {
                TimeField(form.time, editable) { time -> model.change { it.copy(time = time) } }
            }
            OutlinedTextField(
                form.note, { note -> model.change { it.copy(note = note.take(2000)) } }, Modifier.fillMaxWidth(),
                enabled = editable, label = { Text(stringResource(R.string.maintenance_note)) }, minLines = 3,
            )
            PhotoField(form.photo) { photo -> model.change { it.copy(photo = photo) } }
            form.message?.let { Message(it(context), Tone.DANGER) }
            Button(enabled = !form.busy, modifier = Modifier.fillMaxWidth(), onClick = { model.save(context.applicationContext) }) {
                Text(stringResource(R.string.save))
            }
        }
    }
}

@Composable
private fun PhotoField(photo: Uri?, onChange: (Uri?) -> Unit) {
    val context = LocalContext.current
    var target by rememberSaveable { mutableStateOf<Uri?>(null) }
    var denied by rememberSaveable { mutableStateOf(false) }
    val camera = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { taken -> if (taken) onChange(target) }
    val gallery = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri -> if (uri != null) onChange(uri) }

    fun shoot() {
        val uri = newPhotoUri(context)
        target = uri
        camera.launch(uri)
    }

    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { allowed ->
        denied = !allowed
        if (allowed) shoot()
    }
    Section(stringResource(R.string.maintenance_photo)) {
        if (photo != null) {
            AsyncImage(photo, stringResource(R.string.maintenance_photo), Modifier.fillMaxWidth().height(200.dp))
            TextButton(onClick = { onChange(null) }) { Text(stringResource(R.string.photo_remove)) }
        }
        if (denied) Message(stringResource(R.string.camera_denied), Tone.WARNING)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            OutlinedButton(onClick = { if (hasCamera(context)) shoot() else permission.launch(Manifest.permission.CAMERA) }) {
                Text(stringResource(R.string.photo_camera))
            }
            OutlinedButton(onClick = { gallery.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) }) {
                Text(stringResource(R.string.photo_gallery))
            }
        }
    }
}
