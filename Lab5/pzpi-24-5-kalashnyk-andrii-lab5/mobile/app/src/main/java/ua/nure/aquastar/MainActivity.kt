package ua.nure.aquastar

import android.content.Context
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.lifecycle.lifecycleScope
import kotlinx.coroutines.flow.drop
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.launch
import ua.nure.aquastar.notify.WatchService
import ua.nure.aquastar.ui.AquaStarApp

class MainActivity : ComponentActivity() {
    override fun attachBaseContext(base: Context) {
        super.attachBaseContext(base.localized(base.app.settings.value.language))
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent { AquaStarApp(app) }
        lifecycleScope.launch {
            app.settings.map { it.language }.distinctUntilChanged().drop(1).collect { recreate() }
        }
    }

    override fun onStart() {
        super.onStart()
        // Система могла зупинити службу; з відкритого екрана її дозволено запустити знову
        val settings = app.settings.value
        if (settings.token != null && settings.watch) WatchService.start(this)
    }
}
