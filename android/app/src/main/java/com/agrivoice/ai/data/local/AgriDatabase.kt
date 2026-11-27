package com.agrivoice.ai.data.local

import android.content.Context
import androidx.room.Database
import androidx.room.Room
import androidx.room.RoomDatabase
import androidx.room.migration.Migration
import androidx.sqlite.db.SupportSQLiteDatabase

@Database(
    entities = [
        ConversationEntity::class,
        WeatherCacheEntity::class,
        MandiCacheEntity::class,
        KnowledgeCacheEntity::class,
        SchemeCacheEntity::class,
        CropCacheEntity::class,
        AlertCacheEntity::class,
        PendingSyncEntity::class
    ],
    version = 3,
    exportSchema = false
)
abstract class AgriDatabase : RoomDatabase() {
    abstract fun conversationDao(): ConversationDao
    abstract fun weatherCacheDao(): WeatherCacheDao
    abstract fun mandiCacheDao(): MandiCacheDao
    abstract fun knowledgeCacheDao(): KnowledgeCacheDao
    abstract fun schemeCacheDao(): SchemeCacheDao
    abstract fun cropCacheDao(): CropCacheDao
    abstract fun alertCacheDao(): AlertCacheDao
    abstract fun pendingSyncDao(): PendingSyncDao

    companion object {
        @Volatile
        private var INSTANCE: AgriDatabase? = null

        val MIGRATION_1_2 = object : Migration(1, 2) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL(
                    """
                    CREATE TABLE IF NOT EXISTS `crops_cache` (
                        `cropKey` TEXT NOT NULL,
                        `nameEn` TEXT NOT NULL,
                        `nameTe` TEXT,
                        `nameHi` TEXT,
                        `season` TEXT NOT NULL,
                        `payloadJson` TEXT NOT NULL,
                        PRIMARY KEY(`cropKey`)
                    )
                    """.trimIndent()
                )
                db.execSQL(
                    """
                    CREATE TABLE IF NOT EXISTS `alerts_cache` (
                        `id` INTEGER NOT NULL,
                        `alertType` TEXT NOT NULL,
                        `severity` TEXT NOT NULL,
                        `title` TEXT NOT NULL,
                        `message` TEXT NOT NULL,
                        `languageCode` TEXT NOT NULL,
                        `isRead` INTEGER NOT NULL,
                        `createdAt` TEXT NOT NULL,
                        PRIMARY KEY(`id`)
                    )
                    """.trimIndent()
                )
                db.execSQL(
                    """
                    CREATE TABLE IF NOT EXISTS `pending_sync_actions` (
                        `id` INTEGER PRIMARY KEY AUTOINCREMENT NOT NULL,
                        `actionType` TEXT NOT NULL,
                        `payloadJson` TEXT NOT NULL,
                        `createdAtEpochMs` INTEGER NOT NULL,
                        `retryCount` INTEGER NOT NULL
                    )
                    """.trimIndent()
                )
            }
        }

        val MIGRATION_2_3 = object : Migration(2, 3) {
            override fun migrate(db: SupportSQLiteDatabase) {
                db.execSQL(
                    "ALTER TABLE `knowledge_cache` ADD COLUMN `source` TEXT NOT NULL DEFAULT 'ICAR / KVK Agricultural Extension Advisory'"
                )
                db.execSQL(
                    "ALTER TABLE `knowledge_cache` ADD COLUMN `updatedAt` TEXT NOT NULL DEFAULT '2026-11-01'"
                )
            }
        }

        fun getInstance(context: Context): AgriDatabase {
            return INSTANCE ?: synchronized(this) {
                INSTANCE ?: Room.databaseBuilder(
                    context.applicationContext,
                    AgriDatabase::class.java,
                    "agrivoice_local.db"
                )
                    .addMigrations(MIGRATION_1_2, MIGRATION_2_3)
                    .build()
                    .also { INSTANCE = it }
            }
        }
    }
}
