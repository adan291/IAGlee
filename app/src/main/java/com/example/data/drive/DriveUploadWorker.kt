package com.example.data.drive

import android.content.Context
import androidx.work.BackoffPolicy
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

    override suspend fun doWork(): Result {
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
        private const val MAX_RETRIES = 5

        fun enqueue(context: Context) {
            val request = OneTimeWorkRequestBuilder<DriveUploadWorker>()
                .setConstraints(Constraints(requiredNetworkType = NetworkType.CONNECTED))
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS)
                .build()
            // APPEND_OR_REPLACE: lo guardado durante una subida en curso se sube en la siguiente pasada
            WorkManager.getInstance(context)
                .enqueueUniqueWork(UNIQUE_NAME, ExistingWorkPolicy.APPEND_OR_REPLACE, request)
        }
    }
}
