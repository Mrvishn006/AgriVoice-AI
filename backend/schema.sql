-- ==============================================================================
-- AgriVoice AI - MySQL 8.0+ Database Schema
-- Charset: utf8mb4 for full support of Telugu, Hindi, Tamil, and all 22 Indian languages
-- ==============================================================================

CREATE DATABASE IF NOT EXISTS agrivoice_db
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE agrivoice_db;

-- 1. Users
CREATE TABLE IF NOT EXISTS users (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    phone_number VARCHAR(20) NOT NULL UNIQUE,
    email VARCHAR(255) NULL UNIQUE,
    email_verified BOOLEAN NOT NULL DEFAULT FALSE,
    email_verified_at DATETIME NULL,
    full_name VARCHAR(120) NOT NULL DEFAULT 'Farmer',
    pin_hash VARCHAR(255) NOT NULL,
    village VARCHAR(120) NULL,
    district VARCHAR(120) NULL,
    state VARCHAR(100) NULL,
    latitude DOUBLE NULL,
    longitude DOUBLE NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_users_phone (phone_number),
    INDEX idx_users_email (email),
    INDEX idx_users_location (state, district)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. User Preferences
CREATE TABLE IF NOT EXISTS user_preferences (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE,
    preferred_language VARCHAR(16) NOT NULL DEFAULT 'te',
    voice_speed FLOAT NOT NULL DEFAULT 0.95,
    auto_speak_responses BOOLEAN NOT NULL DEFAULT TRUE,
    primary_crops JSON NULL,
    soil_type VARCHAR(60) NULL,
    irrigation_method VARCHAR(60) NULL,
    location_consent BOOLEAN NOT NULL DEFAULT FALSE,
    camera_consent BOOLEAN NOT NULL DEFAULT FALSE,
    mic_consent BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_pref_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Conversation History
CREATE TABLE IF NOT EXISTS conversation_history (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    session_id VARCHAR(64) NOT NULL,
    role VARCHAR(20) NOT NULL COMMENT 'user or assistant',
    language_code VARCHAR(16) NOT NULL DEFAULT 'en',
    message_text TEXT NOT NULL,
    input_mode VARCHAR(20) NOT NULL DEFAULT 'voice' COMMENT 'voice or text',
    intent VARCHAR(60) NULL,
    follow_up_questions JSON NULL,
    confidence_note VARCHAR(255) NULL,
    provider_used VARCHAR(60) NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_conv_user_session (user_id, session_id, created_at),
    CONSTRAINT fk_conv_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Crop Information
CREATE TABLE IF NOT EXISTS crops (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    crop_key VARCHAR(64) NOT NULL UNIQUE,
    name_en VARCHAR(120) NOT NULL,
    name_te VARCHAR(120) NULL,
    name_hi VARCHAR(120) NULL,
    season VARCHAR(80) NOT NULL COMMENT 'Kharif, Rabi, Zaid, Perennial',
    water_requirement_mm VARCHAR(80) NULL,
    ideal_soil VARCHAR(180) NULL,
    common_diseases JSON NULL,
    cultivation_summary TEXT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. Crop Analysis Records (Crop Doctor AI)
CREATE TABLE IF NOT EXISTS crop_analysis_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    image_path VARCHAR(512) NOT NULL,
    crop_type VARCHAR(100) NULL,
    crop_age_days INT NULL,
    reported_symptoms TEXT NULL,
    affected_area VARCHAR(120) NULL,
    language_code VARCHAR(16) NOT NULL DEFAULT 'en',
    possible_causes JSON NOT NULL,
    confidence_level VARCHAR(20) NOT NULL COMMENT 'low, medium, high',
    confidence_score FLOAT NOT NULL DEFAULT 0.0,
    follow_up_questions JSON NULL,
    safe_next_steps JSON NOT NULL,
    prevention_guidance JSON NOT NULL,
    recommend_expert BOOLEAN NOT NULL DEFAULT TRUE,
    disclaimer TEXT NOT NULL,
    provider_used VARCHAR(60) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_crop_analysis_user (user_id, created_at),
    CONSTRAINT fk_analysis_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. Weather Records (Cache + Audit)
CREATE TABLE IF NOT EXISTS weather_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    location_key VARCHAR(120) NOT NULL,
    latitude DOUBLE NOT NULL,
    longitude DOUBLE NOT NULL,
    temperature_c FLOAT NOT NULL,
    humidity_pct FLOAT NOT NULL,
    wind_speed_kmh FLOAT NOT NULL,
    rainfall_mm FLOAT NOT NULL DEFAULT 0.0,
    condition_text VARCHAR(120) NOT NULL,
    forecast_json JSON NOT NULL,
    farming_alerts_json JSON NOT NULL,
    data_source VARCHAR(80) NOT NULL,
    is_live BOOLEAN NOT NULL DEFAULT TRUE,
    fetched_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_weather_loc_time (location_key, fetched_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. Market Price Records (Mandi Intelligence)
CREATE TABLE IF NOT EXISTS market_price_records (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    commodity VARCHAR(120) NOT NULL,
    variety VARCHAR(120) NULL,
    grade VARCHAR(60) NULL,
    market_name VARCHAR(150) NOT NULL,
    district VARCHAR(120) NOT NULL,
    state VARCHAR(100) NOT NULL,
    min_price_inr DECIMAL(10, 2) NOT NULL,
    max_price_inr DECIMAL(10, 2) NOT NULL,
    modal_price_inr DECIMAL(10, 2) NOT NULL,
    price_per_kg_inr DECIMAL(10, 2) NULL,
    unit VARCHAR(40) NOT NULL DEFAULT 'Quintal',
    data_source VARCHAR(120) NOT NULL,
    source_status VARCHAR(32) NOT NULL DEFAULT 'DEMO',
    record_hash VARCHAR(64) NULL,
    is_live BOOLEAN NOT NULL DEFAULT FALSE,
    is_demo BOOLEAN NOT NULL DEFAULT TRUE,
    price_date DATE NOT NULL,
    fetched_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_mandi_lookup (commodity, state, market_name, price_date),
    INDEX idx_mandi_district_date (district, price_date),
    INDEX idx_mandi_hash (record_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. User Alerts
CREATE TABLE IF NOT EXISTS user_alerts (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    alert_type VARCHAR(40) NOT NULL COMMENT 'weather, irrigation, pest, market, scheme',
    severity VARCHAR(20) NOT NULL DEFAULT 'info' COMMENT 'info, advisory, warning',
    title VARCHAR(180) NOT NULL,
    message TEXT NOT NULL,
    language_code VARCHAR(16) NOT NULL DEFAULT 'en',
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_alerts_user (user_id, is_read, created_at),
    CONSTRAINT fk_alerts_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. Email Verification & Login OTP Tokens (stores HMAC-SHA256 hashes only)
CREATE TABLE IF NOT EXISTS email_verification_tokens (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL,
    purpose VARCHAR(32) NOT NULL DEFAULT 'verify_email' COMMENT 'verify_email or login_otp',
    otp_hash VARCHAR(128) NOT NULL,
    attempt_count INT NOT NULL DEFAULT 0,
    max_attempts INT NOT NULL DEFAULT 5,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    invalidated_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_email_otp_lookup (user_id, email, purpose, created_at),
    INDEX idx_email_otp_expires (expires_at),
    CONSTRAINT fk_email_otp_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. Password Reset Tokens (stores HMAC-SHA256 hashes only)
CREATE TABLE IF NOT EXISTS password_reset_tokens (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    email VARCHAR(255) NOT NULL,
    token_hash VARCHAR(128) NOT NULL,
    expires_at DATETIME NOT NULL,
    used_at DATETIME NULL,
    invalidated_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_pwd_reset_hash (token_hash),
    INDEX idx_pwd_reset_user (user_id, created_at),
    CONSTRAINT fk_pwd_reset_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. Email Notification Delivery Logs
CREATE TABLE IF NOT EXISTS email_notification_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NULL,
    recipient_email VARCHAR(255) NOT NULL,
    email_type VARCHAR(48) NOT NULL,
    subject VARCHAR(255) NOT NULL,
    provider VARCHAR(40) NOT NULL DEFAULT 'resend',
    provider_message_id VARCHAR(128) NULL,
    idempotency_key VARCHAR(128) NULL UNIQUE,
    delivery_status VARCHAR(32) NOT NULL DEFAULT 'queued' COMMENT 'queued, provider_accepted, delivered, failed, skipped_unconfigured',
    error_message TEXT NULL,
    attempt_count INT NOT NULL DEFAULT 0,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_email_log_recipient (recipient_email, email_type, created_at),
    INDEX idx_email_log_user (user_id, created_at),
    CONSTRAINT fk_email_log_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. User Email Notification Preferences
CREATE TABLE IF NOT EXISTS user_notification_preferences (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL UNIQUE,
    advisories_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    announcements_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    feature_updates_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    account_updates_enabled BOOLEAN NOT NULL DEFAULT TRUE,
    security_alerts_enabled BOOLEAN NOT NULL DEFAULT TRUE COMMENT 'Mandatory security alerts; cannot be disabled',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_notif_pref_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. User Bookmarks (Knowledge, Schemes, Crop Disease Guides)
CREATE TABLE IF NOT EXISTS user_bookmarks (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    item_id VARCHAR(120) NOT NULL,
    item_kind VARCHAR(32) NOT NULL COMMENT 'knowledge, scheme, disease',
    title VARCHAR(255) NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_bookmarks_user (user_id, created_at),
    CONSTRAINT fk_bookmark_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. User Search History
CREATE TABLE IF NOT EXISTS user_search_history (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT NOT NULL,
    feature VARCHAR(32) NOT NULL COMMENT 'mandi, weather, knowledge, schemes',
    query_text VARCHAR(255) NOT NULL,
    filters_json JSON NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_search_history_user (user_id, feature, created_at),
    CONSTRAINT fk_search_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
