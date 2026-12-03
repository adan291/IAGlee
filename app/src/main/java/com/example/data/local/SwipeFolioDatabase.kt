package com.example.data.local

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.TypeConverter
import androidx.room.TypeConverters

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

@Database(
    entities = [FolderEntity::class, MediaItemEntity::class],
    version = 1,
    exportSchema = false
)
@TypeConverters(SwipeFolioConverters::class)
abstract class SwipeFolioDatabase : RoomDatabase() {
    abstract fun dao(): SwipeFolioDao

    companion object {
        @Volatile
        private var INSTANCE: SwipeFolioDatabase? = null

        fun getInstance(context: Context): SwipeFolioDatabase {
            return INSTANCE ?: synchronized(this) {
                INSTANCE ?: Room.databaseBuilder(
                    context.applicationContext,
                    SwipeFolioDatabase::class.java,
                    "swipefolio.db"
                )
                    .fallbackToDestructiveMigration(dropAllTables = true)
                    .build()
                    .also { INSTANCE = it }
            }
        }
    }
}
