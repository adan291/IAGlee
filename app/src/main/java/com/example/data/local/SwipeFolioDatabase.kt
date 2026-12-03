package com.example.data.local

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

class SwipeFolioConverters {
    @TypeConverter
    fun fromMediaKind(kind: MediaKind): String = kind.name

    @TypeConverter
    fun toMediaKind(value: String): MediaKind =
        runCatching { MediaKind.valueOf(value) }.getOrDefault(MediaKind.OTHER)

    @TypeConverter
    fun fromMediaStatus(status: MediaStatus): String = status.name

    @TypeConverter
    fun toMediaStatus(value: String): MediaStatus =
        runCatching { MediaStatus.valueOf(value) }.getOrDefault(MediaStatus.QUEUED)
}

/** v1 -> v2: soporte de la galería real (MediaStore) sin copiar archivos. */
val MIGRATION_1_2 = object : Migration(1, 2) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL("ALTER TABLE `media_items` ADD COLUMN `isMediaStore` INTEGER NOT NULL DEFAULT 0")
        db.execSQL("ALTER TABLE `media_items` ADD COLUMN `dateTakenMs` INTEGER")
        db.execSQL("ALTER TABLE `media_items` ADD COLUMN `appliedFolderId` INTEGER")
    }
}

/** v2 -> v3: carpeta sincronizada con Google Drive. */
val MIGRATION_2_3 = object : Migration(2, 3) {
    override fun migrate(db: SupportSQLiteDatabase) {
        db.execSQL("ALTER TABLE `folders` ADD COLUMN `isDriveSync` INTEGER NOT NULL DEFAULT 0")
        db.execSQL("ALTER TABLE `media_items` ADD COLUMN `driveFileId` TEXT")
    }
}

val ALL_MIGRATIONS = arrayOf(MIGRATION_1_2, MIGRATION_2_3)

@Database(
    entities = [FolderEntity::class, MediaItemEntity::class],
    version = 3,
    exportSchema = true
)
@TypeConverters(SwipeFolioConverters::class)
abstract class SwipeFolioDatabase : RoomDatabase() {
    abstract fun dao(): SwipeFolioDao

    companion object {
        @Volatile
        private var INSTANCE: SwipeFolioDatabase? = null

        fun getInstance(context: Context): SwipeFolioDatabase {
            return INSTANCE ?: synchronized(this) {
                // Sin fallbackToDestructiveMigration: perder la base de datos borraría a qué
                // carpeta pertenece cada foto. Cada cambio de esquema debe traer su migración.
                INSTANCE ?: Room.databaseBuilder(
                    context.applicationContext,
                    SwipeFolioDatabase::class.java,
                    "swipefolio.db"
                )
                    .addMigrations(*ALL_MIGRATIONS)
                    .build()
                    .also { INSTANCE = it }
            }
        }
    }
}
