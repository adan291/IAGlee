package com.example

import android.graphics.Color
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.SystemBarStyle
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.activity.viewModels
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.example.ui.SwipeFolioApp
import com.example.ui.SwipeFolioViewModel
import com.example.ui.theme.SwipeFolioTheme
import com.example.ui.theme.isDark

class MainActivity : ComponentActivity() {

    private val viewModel: SwipeFolioViewModel by viewModels()

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            val theme by viewModel.theme.collectAsStateWithLifecycle()
            val dark = theme.isDark()
            // Iconos de la barra de estado legibles con cualquier tema (claro sobre oscuro y al revés)
            LaunchedEffect(dark) {
                val style = if (dark) {
                    SystemBarStyle.dark(Color.TRANSPARENT)
                } else {
                    SystemBarStyle.light(Color.TRANSPARENT, Color.TRANSPARENT)
                }
                enableEdgeToEdge(statusBarStyle = style, navigationBarStyle = style)
            }
            SwipeFolioTheme(appTheme = theme) {
                SwipeFolioApp(viewModel = viewModel)
            }
        }
    }
}
