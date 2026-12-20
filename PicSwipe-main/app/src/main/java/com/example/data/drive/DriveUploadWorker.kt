package com.example.data.drive

import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.content.pm.ServiceInfo
import android.os.Build
import androidx.core.app.NotificationCompat
import androidx.work.BackoffPolicy
import androidx.work.ForegroundInfo
import androidx.work.OutOfQuotaPolicy
import androidx.work.Constraints
import androidx.work.CoroutineWorker
import androidx.work.ExistingWorkPolicy
import androidx.work.NetworkType
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import androidx.work.workDataOf
import com.example.data.local.SwipeFolioDatabase
import com.example.data.storage.MediaStorageHelper
import java.util.concurrent.TimeUnit

/** Sube en segundo plano: sobrevive a cerrar la app y espera a tener red. */
class DriveUploadWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun getForegroundInfo(): ForegroundInfo = foregroundInfo(0, 0)

    private fun foregroundInfo(done: Int, total: Int): ForegroundInfo {
        val manager = applicationContext.getSystemService(NotificationManager::class.java)
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            manager.createNotificationChannel(
                NotificationChannel(CHANNEL_ID, "Subidas a Drive", NotificationManager.IMPORTANCE_LOW)
            )
        }
        val text = if (total > 0) "$done de $total" else "Preparando…"
        val notification = NotificationCompat.Builder(applicationContext, CHANNEL_ID)
            .setSmallIcon(android.R.drawable.stat_sys_upload)
            .setContentTitle("Subiendo fotos a Drive")
            .setContentText(text)
            .setProgress(total, done, total == 0)
            .setOngoing(true)
            .setOnlyAlertOnce(true)
            .build()
        return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ForegroundInfo(NOTIFICATION_ID, notification, ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        } else {
            ForegroundInfo(NOTIFICATION_ID, notification)
        }
    }

    override suspend fun doWork(): Result {
        // En primer plano: el sistema no mata la subida al bloquear el móvil
        runCatching { setForeground(foregroundInfo(0, 0)) }
        val token = runCatching { DriveAuth.silentToken(applicationContext) }.getOrNull()
            ?: return Result.failure(workDataOf(KEY_ERROR to ERROR_AUTH))

        val storage = MediaStorageHelper(applicationContext)
        val uploader = DriveUploader(
            dao = SwipeFolioDatabase.getInstance(applicationContext).dao(),
            drive = DriveRestClient(),
            opener = storage::openForUpload,
            cacheDir = applicationContext.cacheDir
        )
        val result = uploader.uploadPending(token) { done, total ->
            setProgress(workDataOf(KEY_DONE to done, KEY_TOTAL to total))
            runCatching { setForeground(foregroundInfo(done, total)) }
        }
        val output = workDataOf(
            KEY_UPLOADED to result.uploaded,
            KEY_FAILED to result.failed,
            KEY_ERROR to (if (result.authError) ERROR_AUTH else result.lastError)
        )
        return when {
            // Un 401 suele ser un token caducado: un reintento obtiene uno nuevo
            result.authError && runAttemptCount < 1 -> Result.retry()
            result.authError -> Result.failure(output)
            result.failed > 0 && runAttemptCount < MAX_RETRIES -> Result.retry()
            result.failed > 0 -> Result.failure(output)
            else -> Result.success(output)
        }
    }

    companion object {
        const val UNIQUE_NAME = "drive_upload"
        const val KEY_DONE = "done"
        const val KEY_TOTAL = "total"
        const val KEY_UPLOADED = "uploaded"
        const val KEY_FAILED = "failed"
        const val KEY_ERROR = "error"
        const val ERROR_AUTH = "AUTH"
        private const val CHANNEL_ID = "drive_upload"
        private const val NOTIFICATION_ID = 4201
        private const val MAX_RETRIES = 5

        fun enqueue(context: Context) {
            val request = OneTimeWorkRequestBuilder<DriveUploadWorker>()
                .setConstraints(Constraints(requiredNetworkType = NetworkType.CONNECTED))
                // Empieza ya; si el sistema no da cupo inmediato, se ejecuta como tarea normal
                .setExpedited(OutOfQuotaPolicy.RUN_AS_NON_EXPEDITED_WORK_REQUEST)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .build()
            // APPEND_OR_REPLACE: lo guardado durante una subida en curso se sube en la siguiente pasada
            WorkManager.getInstance(context)
                .enqueueUniqueWork(UNIQUE_NAME, ExistingWorkPolicy.APPEND_OR_REPLACE, request)
        }
    }
}
