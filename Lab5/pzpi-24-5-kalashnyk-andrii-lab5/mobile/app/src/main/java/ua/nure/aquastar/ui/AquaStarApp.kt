package ua.nure.aquastar.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import java.time.ZoneId
import java.util.Locale
import ua.nure.aquastar.App
import ua.nure.aquastar.R
import ua.nure.aquastar.logic.Formats

private class Tab(val route: String, val title: Int, val icon: Int)

private val TABS = listOf(
    Tab("aquariums", R.string.tab_aquariums, R.drawable.ic_home),
    Tab("events", R.string.tab_events, R.drawable.ic_bell),
    Tab("settings", R.string.tab_settings, R.drawable.ic_settings),
)

@Composable
fun AquaStarApp(app: App) {
    val settings by app.settings.collectAsStateWithLifecycle()
    val zone = runCatching { ZoneId.of(settings.timezone) }.getOrDefault(ZoneId.systemDefault())
    AquaStarTheme {
        CompositionLocalProvider(LocalFormats provides Formats(Locale.forLanguageTag(settings.language), zone)) {
            // Без токена (вихід або відповідь 401) уся навігація зникає разом зі своїми даними
            if (settings.token == null) LoginScreen(app) else Main(app)
        }
    }
}

@Composable
private fun Main(app: App) {
    val navigation = rememberNavController()
    val entry by navigation.currentBackStackEntryAsState()
    val route = entry?.destination?.route
    Scaffold(
        contentWindowInsets = WindowInsets(0),
        bottomBar = {
            if (TABS.any { it.route == route }) NavigationBar {
                TABS.forEach { tab ->
                    NavigationBarItem(
                        selected = route == tab.route,
                        onClick = {
                            navigation.navigate(tab.route) {
                                popUpTo("aquariums") { saveState = true }
                                launchSingleTop = true
                                restoreState = true
                            }
                        },
                        icon = { Icon(painterResource(tab.icon), null, Modifier.size(24.dp)) },
                        label = { Text(stringResource(tab.title)) },
                    )
                }
            }
        },
    ) { padding ->
        Box(Modifier.padding(padding).consumeWindowInsets(padding)) { Routes(app, navigation) }
    }
}

@Composable
private fun Routes(app: App, navigation: NavHostController) {
    val id = listOf(navArgument("id") { type = NavType.LongType })
    val back: () -> Unit = { navigation.popBackStack() }
    NavHost(navigation, startDestination = "aquariums") {
        composable("aquariums") {
            AquariumsScreen(app, onOpen = { navigation.navigate("aquarium/$it") }, onScan = { navigation.navigate("scan") })
        }
        composable("events") { EventsScreen(app) }
        composable("settings") { SettingsScreen(app) }
        composable("scan") {
            ScanScreen(app, back) { aquarium ->
                navigation.navigate("aquarium/$aquarium") { popUpTo("aquariums") }
            }
        }
        composable("aquarium/{id}", id) { entry ->
            val aquarium = entry.arguments!!.getLong("id")
            AquariumScreen(
                app, aquarium, back,
                onDevice = { navigation.navigate("aquarium/$aquarium/device") },
                onMaintenance = { navigation.navigate("aquarium/$aquarium/maintenance") },
            )
        }
        composable("aquarium/{id}/maintenance", id) { entry -> MaintenanceScreen(app, entry.arguments!!.getLong("id"), back) }
        composable("aquarium/{id}/device", id) { entry ->
            DeviceScreen(app, entry.arguments!!.getLong("id"), back) { navigation.navigate("calibration/$it") }
        }
        composable("calibration/{id}", id) { entry -> CalibrationScreen(app, entry.arguments!!.getLong("id"), back) }
    }
}
