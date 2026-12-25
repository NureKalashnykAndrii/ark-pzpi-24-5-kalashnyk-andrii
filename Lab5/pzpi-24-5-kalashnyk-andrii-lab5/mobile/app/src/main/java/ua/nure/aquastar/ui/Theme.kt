package ua.nure.aquastar.ui

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color

// Ті самі кольори, що й у вебклієнті
private val Colors = lightColorScheme(
    primary = Color(0xFF0F766E),
    onPrimary = Color.White,
    primaryContainer = Color(0xFFE2F1EF),
    onPrimaryContainer = Color(0xFF0B4F4A),
    secondaryContainer = Color(0xFFE2F1EF),
    onSecondaryContainer = Color(0xFF0B4F4A),
    background = Color(0xFFF3F7F8),
    surface = Color(0xFFF3F7F8),
    surfaceContainer = Color.White,
    surfaceContainerLow = Color.White,
    surfaceContainerHigh = Color.White,
    surfaceContainerHighest = Color.White,
    error = Color(0xFFB42318),
)

enum class Tone(val color: Color, val background: Color) {
    SUCCESS(Color(0xFF17663A), Color(0xFFE3F4E8)),
    WARNING(Color(0xFF8A4B00), Color(0xFFFDF0DC)),
    DANGER(Color(0xFFB42318), Color(0xFFFDE8E6)),
    MUTED(Color(0xFF52666B), Color(0xFFEAF0F1)),
}

@Composable
fun AquaStarTheme(content: @Composable () -> Unit) = MaterialTheme(colorScheme = Colors, content = content)
