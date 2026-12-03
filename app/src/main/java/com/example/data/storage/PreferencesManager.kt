package com.example.data.storage

import android.content.Context
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.longPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

private val Context.dataStore by preferencesDataStore(name = "swipefolio_prefs")

class PreferencesManager(private val context: Context) {
    private val keyActiveFolderId = longPreferencesKey("active_folder_id")
    private val keyLastSourceLabel = stringPreferencesKey("last_source_label")
    private val keyTheme = stringPreferencesKey("theme")

    /** Nombre del tema elegido (AppTheme.name); null = automático. */
    val theme: Flow<String?> = context.dataStore.data.map { prefs -> prefs[keyTheme] }

    suspend fun setTheme(name: String) {
        context.dataStore.edit { prefs -> prefs[keyTheme] = name }
    }

    val activeFolderId: Flow<Long?> = context.dataStore.data.map { prefs ->
        prefs[keyActiveFolderId]
    }

    val lastSourceLabel: Flow<String?> = context.dataStore.data.map { prefs ->
        prefs[keyLastSourceLabel]
    }

    suspend fun setActiveFolderId(folderId: Long) {
        context.dataStore.edit { prefs ->
            prefs[keyActiveFolderId] = folderId
        }
    }

    suspend fun setLastSourceLabel(label: String) {
        context.dataStore.edit { prefs ->
            prefs[keyLastSourceLabel] = label
        }
    }
}
