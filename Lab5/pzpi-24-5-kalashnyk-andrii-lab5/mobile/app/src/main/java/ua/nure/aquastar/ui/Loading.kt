package ua.nure.aquastar.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import ua.nure.aquastar.R
import ua.nure.aquastar.data.ApiException

/** Дані екрана: останнє вдале завантаження лишається видимим і під час помилки. */
data class Loaded<T>(val data: T? = null, val error: ApiException? = null, val pulling: Boolean = false)

abstract class LoadViewModel<T : Any> : ViewModel() {
    private val mutable = MutableStateFlow(Loaded<T>())
    val state = mutable.asStateFlow()
    private var job: Job? = null

    protected abstract suspend fun load(): T

    /** Чергове оновлення за часом: не перериває запит, який ще триває. */
    fun poll() {
        if (job?.isActive != true) refresh()
    }

    /** pulled - користувач потягнув список: показати індикатор. */
    fun refresh(pulled: Boolean = false) {
        job?.cancel()
        if (pulled) mutable.update { it.copy(pulling = true) }
        job = viewModelScope.launch {
            try {
                val data = load()
                mutable.value = Loaded(data)
            } catch (e: ApiException) {
                mutable.update { it.copy(error = e, pulling = false) }
            }
        }
    }
}

/** Оновлює дані, доки екран видно. */
@Composable
fun RefreshEvery(seconds: Long, refresh: () -> Unit) {
    val owner = LocalLifecycleOwner.current
    LaunchedEffect(owner) {
        owner.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while (true) {
                refresh()
                delay(seconds * 1000)
            }
        }
    }
}

/** Завантаження, помилка або вміст із прокруткою та оновленням потягуванням. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun <T : Any> LoadedColumn(
    model: LoadViewModel<T>,
    modifier: Modifier = Modifier,
    seconds: Long = 15,
    content: @Composable (T) -> Unit,
) {
    val state by model.state.collectAsStateWithLifecycle()
    RefreshEvery(seconds, model::poll)
    PullToRefreshBox(
        isRefreshing = state.pulling,
        onRefresh = { model.refresh(pulled = true) },
        modifier = modifier.fillMaxSize(),
    ) {
        val data = state.data
        val error = state.error
        if (data == null && error == null) {
            Box(Modifier.fillMaxSize(), Alignment.Center) { CircularProgressIndicator() }
            return@PullToRefreshBox
        }
        Column(
            Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            if (error != null) {
                Message(LocalContext.current.describe(error), Tone.DANGER)
                if (data == null) OutlinedButton(onClick = { model.refresh() }) { Text(stringResource(R.string.retry)) }
                else Text(stringResource(R.string.stale), color = Tone.MUTED.color)
            }
            if (data != null) content(data)
        }
    }
}

@Composable
fun EmptyText(text: String) {
    Text(text, Modifier.padding(vertical = 24.dp), color = Tone.MUTED.color, textAlign = TextAlign.Start)
}
