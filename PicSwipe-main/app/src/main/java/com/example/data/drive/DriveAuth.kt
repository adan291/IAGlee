package com.example.data.drive

import android.content.Context
import com.google.android.gms.auth.api.identity.AuthorizationRequest
import com.google.android.gms.auth.api.identity.AuthorizationResult
import com.google.android.gms.auth.api.identity.Identity
import com.google.android.gms.common.api.Scope
import kotlinx.coroutines.tasks.await

/**
 * Autorización de Google para Drive.
 *
 * drive.file: la app solo puede ver y modificar los archivos que ella crea. Es un
 * permiso no sensible (no requiere verificación de Google) y no expone el resto del Drive.
 * Requiere un cliente OAuth de tipo Android registrado con el paquete y la SHA-1 de la firma.
 */
object DriveAuth {
    const val SCOPE_DRIVE_FILE = "https://www.googleapis.com/auth/drive.file"

    private fun request(): AuthorizationRequest =
        AuthorizationRequest.builder()
            .setRequestedScopes(listOf(Scope(SCOPE_DRIVE_FILE)))
            .build()

    /** Si el usuario aún no ha concedido el permiso, el resultado trae un PendingIntent que mostrar. */
    suspend fun authorize(context: Context): AuthorizationResult =
        Identity.getAuthorizationClient(context).authorize(request()).await()

    /** Token sin interacción (para segundo plano). null si hace falta que el usuario acepte. */
    suspend fun silentToken(context: Context): String? {
        val result = authorize(context)
        return if (result.hasResolution()) null else result.accessToken
    }
}
