package ru.kodnovorossii.app.ui.screens

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Event
import androidx.compose.material.icons.filled.FavoriteBorder
import androidx.compose.material.icons.filled.Map
import androidx.compose.material.icons.filled.Search
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavController
import ru.kodnovorossii.app.AppViewModel
import ru.kodnovorossii.app.ui.components.Logo
import ru.kodnovorossii.app.ui.components.PhotoHeader
import ru.kodnovorossii.app.ui.components.PlaceCard

@Composable
fun HomeScreen(vm: AppViewModel, nav: NavController) {
    val bundle by vm.bundle.collectAsStateWithLifecycle()
    val favorites by vm.favoriteIds.collectAsStateWithLifecycle()
    val featured = remember(bundle) {
        bundle?.places.orEmpty().filter { !it.photos.isNullOrEmpty() }
            .sortedWith(compareByDescending<ru.kodnovorossii.app.data.PlaceDto> { it.views }.thenByDescending { it.rating })
            .take(4)
    }

    val palette = MaterialTheme.colorScheme
    LazyColumn(
        modifier = Modifier.fillMaxSize().background(Brush.verticalGradient(
            listOf(palette.primaryContainer, palette.background, palette.background)
        )),
        contentPadding = PaddingValues(start = 16.dp, end = 16.dp, top = 10.dp, bottom = 24.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        item {
            Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                Logo(40.dp)
                Column(Modifier.weight(1f).padding(start = 10.dp)) {
                    Text("Код Новороссии", style = MaterialTheme.typography.titleMedium)
                    Text("Гид по региону", style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
                }
                IconButton(onClick = { nav.navigate("favorites") }) { Icon(Icons.Filled.FavoriteBorder, "Избранное") }
                IconButton(onClick = { nav.navigate("settings") }) { Icon(Icons.Filled.Settings, "Настройки") }
            }
        }
        item {
            PhotoHeader("Откройте Донбасс", "МЕСТА, СОБЫТИЯ И МАРШРУТЫ", height = 256.dp, rounded = true) {
                Spacer(Modifier.height(12.dp))
                Button(
                    onClick = { nav.navigate("map") },
                    colors = ButtonDefaults.buttonColors(containerColor = Color.White, contentColor = Color(0xFF143775)),
                ) {
                    Icon(Icons.Filled.Map, null, Modifier.size(18.dp))
                    Spacer(Modifier.width(8.dp))
                    Text("Открыть карту")
                }
            }
        }
        item {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                HomeShortcut("Найти место", "Каталог", Icons.Filled.Search, Modifier.weight(1f), palette.primary) { nav.navigate("catalog") }
                HomeShortcut("Куда пойти", "Афиша", Icons.Filled.Event, Modifier.weight(1f), palette.tertiary) { nav.navigate("events") }
            }
        }
        if (featured.isNotEmpty()) {
            item { Text("Популярные места", style = MaterialTheme.typography.headlineMedium) }
            items(featured, key = { it.id }) { place ->
                PlaceCard(place, place.id in favorites, vm.distanceTo(place), { vm.toggleFavorite(place) }) {
                    nav.navigate("place/${place.id}")
                }
            }
        }
    }
}

@Composable
private fun HomeShortcut(title: String, subtitle: String, icon: ImageVector, modifier: Modifier, accent: Color, onClick: () -> Unit) {
    val dark = ru.kodnovorossii.app.ui.theme.LocalDark.current
    val start = if (dark) lerp(accent, Color(0xFF10223A), .67f) else accent
    val end = lerp(start, Color(0xFF071F49), .55f)
    Surface(onClick = onClick, modifier = modifier, shape = RoundedCornerShape(22.dp)) {
        Column(
            Modifier.fillMaxWidth().background(Brush.linearGradient(listOf(start, end))).padding(14.dp),
            verticalArrangement = Arrangement.spacedBy(5.dp),
        ) {
            Surface(shape = RoundedCornerShape(12.dp), color = Color.White.copy(alpha = .17f)) {
                Icon(icon, null, Modifier.padding(9.dp).size(21.dp), tint = Color.White)
            }
            Text(title, style = MaterialTheme.typography.titleMedium, color = Color.White)
            Text(subtitle, style = MaterialTheme.typography.bodySmall, color = Color(0xFFDCEEFF))
        }
    }
}
