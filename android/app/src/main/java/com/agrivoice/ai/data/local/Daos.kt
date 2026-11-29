package com.agrivoice.ai.data.local

import androidx.room.Dao
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Dao
interface ConversationDao {
    @Query("SELECT * FROM conversation_messages ORDER BY createdAtEpochMs ASC, id ASC")
    fun observeAll(): Flow<List<ConversationEntity>>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(message: ConversationEntity): Long

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insertAll(messages: List<ConversationEntity>)

    @Query("DELETE FROM conversation_messages")
    suspend fun clearAll()
}

@Dao
interface WeatherCacheDao {
    @Query("SELECT * FROM weather_cache WHERE id = 1")
    suspend fun getLatest(): WeatherCacheEntity?

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(cache: WeatherCacheEntity)
}

@Dao
interface MandiCacheDao {
    @Query("SELECT * FROM mandi_cache WHERE filterKey = :filterKey")
    suspend fun getByKey(filterKey: String): MandiCacheEntity?

    @Query("SELECT * FROM mandi_cache ORDER BY savedAtEpochMs DESC")
    suspend fun getAll(): List<MandiCacheEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(cache: MandiCacheEntity)
}

@Dao
interface KnowledgeCacheDao {
    @Query("SELECT * FROM knowledge_cache")
    suspend fun getAll(): List<KnowledgeCacheEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(items: List<KnowledgeCacheEntity>)
}

@Dao
interface SchemeCacheDao {
    @Query("SELECT * FROM schemes_cache")
    suspend fun getAll(): List<SchemeCacheEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(items: List<SchemeCacheEntity>)
}

@Dao
interface CropCacheDao {
    @Query("SELECT * FROM crops_cache ORDER BY nameEn ASC")
    suspend fun getAll(): List<CropCacheEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(items: List<CropCacheEntity>)
}

@Dao
interface AlertCacheDao {
    @Query("SELECT * FROM alerts_cache ORDER BY id DESC")
    fun observeAll(): Flow<List<AlertCacheEntity>>

    @Query("SELECT * FROM alerts_cache ORDER BY id DESC")
    suspend fun getAll(): List<AlertCacheEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(items: List<AlertCacheEntity>)

    @Query("UPDATE alerts_cache SET isRead = 1 WHERE id = :alertId")
    suspend fun markRead(alertId: Long)

    @Query("DELETE FROM alerts_cache")
    suspend fun clearAll()
}

@Dao
interface PendingSyncDao {
    @Query("SELECT COUNT(*) FROM pending_sync_actions")
    fun observePendingCount(): Flow<Int>

    @Query("SELECT * FROM pending_sync_actions ORDER BY createdAtEpochMs ASC, id ASC")
    suspend fun getAll(): List<PendingSyncEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun insert(item: PendingSyncEntity): Long

    @Query("DELETE FROM pending_sync_actions WHERE id = :id")
    suspend fun deleteById(id: Long)

    @Query("UPDATE pending_sync_actions SET retryCount = retryCount + 1 WHERE id = :id")
    suspend fun incrementRetry(id: Long)

    @Query("DELETE FROM pending_sync_actions")
    suspend fun clearAll()
}

@Dao
interface CropAnalysisCacheDao {
    @Query("SELECT * FROM crop_analysis_cache ORDER BY savedAtEpochMs DESC LIMIT :limit")
    suspend fun getRecent(limit: Int = 20): List<CropAnalysisCacheEntity>

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsert(item: CropAnalysisCacheEntity)

    @Insert(onConflict = OnConflictStrategy.REPLACE)
    suspend fun upsertAll(items: List<CropAnalysisCacheEntity>)

    @Query("DELETE FROM crop_analysis_cache WHERE analysisId = :analysisId")
    suspend fun deleteById(analysisId: Long)

    @Query("DELETE FROM crop_analysis_cache")
    suspend fun clearAll()
}
