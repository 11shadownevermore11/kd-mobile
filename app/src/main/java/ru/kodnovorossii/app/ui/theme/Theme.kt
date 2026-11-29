package ru.kodnovorossii.app.ui.theme

import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Typography
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/** Цвета бренда и смысловые акценты. */
object Brand {
    val Red = Color(0xFFE3263A)
    val Blue = Color(0xFF1B4FA3)
    val Ink = Color(0xFF17191F)
    val Ok = Color(0xFF10805A)
    val Warn = Color(0xFFB26A00)
    val Star = Color(0xFFF2A900)
}

val LocalDark = staticCompositionLocalOf { false }

private val Light = lightColorScheme(
    primary = Color(0xFF174ADA), onPrimary = Color.White, secondary = Color(0xFF006582), onSecondary = Color.White,
    primaryContainer = Color(0xFFDFE9FF), onPrimaryContainer = Color(0xFF102B6D),
    background = Color(0xFFE1ECFF), onBackground = Brand.Ink, surface = Color(0xFFF0F6FF), onSurface = Brand.Ink,
    surfaceVariant = Color(0xFFD8E7FB), onSurfaceVariant = Color(0xFF3E4759), outline = Color(0xFFC9D1DE), outlineVariant = Color(0xFFDCE2EB),
    secondaryContainer = Color(0xFFC5F0FD), onSecondaryContainer = Color(0xFF05394B), tertiary = Color(0xFF9F284C),
    // Слои глубины: фон → карточки → вложенные элементы, чтобы ничего не сливалось
    surfaceContainerLowest = Color(0xFFF6FAFF), surfaceContainerLow = Color(0xFFEAF2FF), surfaceContainer = Color(0xFFF2F7FF),
    surfaceContainerHigh = Color(0xFFD7E6FF), surfaceContainerHighest = Color(0xFFCBDEFF),
)
private val Dark = darkColorScheme(
    // «Ночной Донбасс», как на сайте: золотой акцент огней на тёмно-синем
    primary = Color(0xFFF5C451), onPrimary = Color(0xFF1A1405), secondary = Color(0xFF7FB2FF), onSecondary = Color(0xFF071324),
    primaryContainer = Color(0xFF3A3010), onPrimaryContainer = Color(0xFFFFE6A3),
    background = Color(0xFF071324), onBackground = Color(0xFFF2F6FC), surface = Color(0xFF0C1C33), onSurface = Color(0xFFF2F6FC),
    surfaceVariant = Color(0xFF1C3657), onSurfaceVariant = Color(0xFFC6D3E4), outline = Color(0xFF3A5A82), outlineVariant = Color(0xFF2B4A70),
    secondaryContainer = Color(0xFF2B4A70), onSecondaryContainer = Color(0xFFF2F6FC), tertiary = Color(0xFFFF6B7D),
    // Слои глубины, как на сайте («Ночной Донбасс»): фон темнее, карточки заметно светлее
    surfaceContainerLowest = Color(0xFF071324), surfaceContainerLow = Color(0xFF0E2039), surfaceContainer = Color(0xFF132A46),
    surfaceContainerHigh = Color(0xFF17304F), surfaceContainerHighest = Color(0xFF1C3657),
)

private val Sea = Light.copy(
    primary = Color(0xFF006175), onPrimary = Color.White,
    primaryContainer = Color(0xFFC5EEF5), onPrimaryContainer = Color(0xFF073E4B),
    secondary = Color(0xFF245397), background = Color(0xFFEAF7FA),
    surface = Color(0xFFFCFEFF), surfaceContainer = Color(0xFFFCFEFF),
    surfaceContainerLow = Color(0xFFF2FBFD), surfaceVariant = Color(0xFFDDEDF2),
    onSurfaceVariant = Color(0xFF36535C), outlineVariant = Color(0xFFC5DDE4),
)
private val Sand = Light.copy(
    primary = Color(0xFF864A16), onPrimary = Color.White,
    primaryContainer = Color(0xFFFFE1BD), onPrimaryContainer = Color(0xFF472400),
    secondary = Color(0xFF665132), background = Color(0xFFFBF3E8),
    surface = Color(0xFFFFFBF5), surfaceContainer = Color(0xFFFFFBF5),
    surfaceContainerLow = Color(0xFFFFF7ED), surfaceVariant = Color(0xFFF2E7D6),
    onSurfaceVariant = Color(0xFF5E4B36), outlineVariant = Color(0xFFE7D6BE),
)

data class ThemeOption(val id: String, val title: String, val subtitle: String, val swatch: Color)

val themeOptions = listOf(
    ThemeOption("system", "Как на устройстве", "Следует системной теме Android", Color(0xFF66758C)),
    ThemeOption("light", "Кобальт", "Яркий синий и ледяной голубой", Color(0xFF174ADA)),
    ThemeOption("dark", "Ночной Донбасс", "Глубокий синий и золотые акценты", Color(0xFFF5C451)),
    ThemeOption("sea", "Азовское море", "Бирюза и прохладный голубой", Color(0xFF006175)),
    ThemeOption("sand", "Тёплый берег", "Песочный фон и медные акценты", Color(0xFF864A16)),
)

private val Type = Typography(
    headlineLarge = TextStyle(fontWeight = FontWeight.Black, fontSize = 30.sp, lineHeight = 34.sp, letterSpacing = (-0.5).sp),
    titleSmall = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 14.sp, lineHeight = 19.sp),
    headlineMedium = TextStyle(fontWeight = FontWeight.ExtraBold, fontSize = 24.sp, lineHeight = 28.sp),
    titleLarge = TextStyle(fontWeight = FontWeight.Bold, fontSize = 20.sp, lineHeight = 25.sp),
    titleMedium = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 16.sp, lineHeight = 21.sp),
    bodyLarge = TextStyle(fontSize = 16.sp, lineHeight = 23.sp),
    bodyMedium = TextStyle(fontSize = 14.sp, lineHeight = 20.sp),
    labelLarge = TextStyle(fontWeight = FontWeight.SemiBold, fontSize = 14.sp),
)

private val Shapes = androidx.compose.material3.Shapes(
    extraSmall = androidx.compose.foundation.shape.RoundedCornerShape(8.dp),
    small = androidx.compose.foundation.shape.RoundedCornerShape(12.dp),
    medium = androidx.compose.foundation.shape.RoundedCornerShape(16.dp),
    large = androidx.compose.foundation.shape.RoundedCornerShape(22.dp),
    extraLarge = androidx.compose.foundation.shape.RoundedCornerShape(28.dp),
)

@Composable
fun KodTheme(mode: String, content: @Composable () -> Unit) {
    val scheme = when (mode) {
        "light" -> Light
        "dark" -> Dark
        "sea" -> Sea
        "sand" -> Sand
        else -> if (isSystemInDarkTheme()) Dark else Light
    }
    CompositionLocalProvider(LocalDark provides (scheme === Dark)) {
        MaterialTheme(colorScheme = scheme, typography = Type, shapes = Shapes, content = content)
    }
}
