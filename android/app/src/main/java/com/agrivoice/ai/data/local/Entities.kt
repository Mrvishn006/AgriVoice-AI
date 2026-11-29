package com.agrivoice.ai.data.local

import androidx.room.Entity
import androidx.room.PrimaryKey

@Entity(tableName = "conversation_messages")
data class ConversationEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0L,
    val sessionId: String,
    val role: String, // "user" | "assistant"
    val languageCode: String,
    val messageText: String,
    val inputMode: String,
    val intent: String? = null,
    val followUpQuestionsJson: String = "[]",
    val confidenceNote: String? = null,
    val createdAtEpochMs: Long = System.currentTimeMillis()
)

@Entity(tableName = "weather_cache")
data class WeatherCacheEntity(
    @PrimaryKey val id: Int = 1,
    val locationName: String,
    val latitude: Double,
    val longitude: Double,
    val payloadJson: String,
    val savedAtEpochMs: Long = System.currentTimeMillis()
)

@Entity(tableName = "mandi_cache")
data class MandiCacheEntity(
    @PrimaryKey val filterKey: String,
    val payloadJson: String,
    val savedAtEpochMs: Long = System.currentTimeMillis()
)

@Entity(tableName = "knowledge_cache")
data class KnowledgeCacheEntity(
    @PrimaryKey val id: String,
    val category: String,
    val categoryLabel: String,
    val title: String,
    val summary: String,
    val keyStepsJson: String,
    val cropsApplicableJson: String,
    val source: String = "ICAR / KVK Agricultural Extension Advisory",
    val updatedAt: String = "2026-11-01"
)

@Entity(tableName = "schemes_cache")
data class SchemeCacheEntity(
    @PrimaryKey val id: String,
    val name: String,
    val shortName: String,
    val ministryOrState: String,
    val category: String,
    val summary: String,
    val payloadJson: String,
    val lastVerified: String
)

@Entity(tableName = "crops_cache")
data class CropCacheEntity(
    @PrimaryKey val cropKey: String,
    val nameEn: String,
    val nameTe: String?,
    val nameHi: String?,
    val season: String,
    val payloadJson: String
)

@Entity(tableName = "alerts_cache")
data class AlertCacheEntity(
    @PrimaryKey val id: Long,
    val alertType: String,
    val severity: String,
    val title: String,
    val message: String,
    val languageCode: String,
    val isRead: Boolean,
    val createdAt: String
)

@Entity(tableName = "pending_sync_actions")
data class PendingSyncEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0L,
    val actionType: String, // "profile_update" | "assistant_question" | "alert_read"
    val payloadJson: String,
    val createdAtEpochMs: Long = System.currentTimeMillis(),
    val retryCount: Int = 0
)

@Entity(tableName = "crop_analysis_cache")
data class CropAnalysisCacheEntity(
    @PrimaryKey val analysisId: Long,
    val cropType: String?,
    val confidenceLevel: String,
    val confidenceScore: Float,
    val providerUsed: String,
    val payloadJson: String,
    val savedAtEpochMs: Long = System.currentTimeMillis()
)
