export interface AuthResponse {
  access_token: string;
  token_type: string;
  user_id: number;
  full_name: string;
  preferred_language: string;
  email?: string | null;
  email_verified?: boolean;
}

export type DataClassification =
  | "LIVE API DATA"
  | "REAL LOCAL AI INFERENCE"
  | "VERIFIED OFFLINE KNOWLEDGE"
  | "USER-PROVIDED DATA"
  | "CACHED HISTORICAL DATA"
  | "DEMONSTRATION DATA"
  | "UNAVAILABLE";

export interface LanguageInfo {
  code: string;
  bcp47_locale: string;
  name_en: string;
  native_name: string;
  is_scheduled_indian: boolean;
  priority_tested: boolean;
  ui_localized: boolean;
  speech_support_note: string;
}

export interface UserProfile {
  user_id: number;
  phone_number: string;
  email?: string | null;
  email_verified: boolean;
  full_name: string;
  village?: string | null;
  district?: string | null;
  state?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  preferred_language: string;
  voice_speed: number;
  auto_speak_responses: boolean;
  primary_crops: string[];
  soil_type?: string | null;
  irrigation_method?: string | null;
}

export interface ProfileUpdateRequest {
  full_name?: string;
  email?: string;
  village?: string;
  district?: string;
  state?: string;
  latitude?: number;
  longitude?: number;
  preferred_language?: string;
  voice_speed?: number;
  auto_speak_responses?: boolean;
  primary_crops?: string[];
  soil_type?: string;
  irrigation_method?: string;
  location_consent?: boolean;
  camera_consent?: boolean;
  mic_consent?: boolean;
}

export interface UserPrefsSnapshot {
  authToken: string;
  userId: number;
  fullName: string;
  phoneNumber: string;
  email: string;
  emailVerified: boolean;
  preferredLanguage: string;
  onboardingCompleted: boolean;
  autoSpeakResponses: boolean;
  voiceSpeed: number;
  voiceId: string;
  voiceVolume: number;
  assistantMode: "auto" | "agriculture" | "general";
  responseStyle: "short" | "balanced" | "detailed";
  continuousConversation: boolean;
  autoDetectLanguage: boolean;
  backendBaseUrl: string;
  district: string;
  state: string;
  latitude: number | null;
  longitude: number | null;
  primaryCrop: string;
  soilType: string;
  irrigationMethod: string;
  notificationsEnabled: boolean;
  lastSyncEpochMs: number;
  themeMode: "system" | "light" | "dark";
}

export interface AssistantMandiMeta {
  requested_commodity?: string | null;
  requested_market?: string | null;
  requested_state?: string | null;
  match_scope?: string;
  status?: string;
  data_source?: string;
  notice?: string;
  last_updated?: string;
}

export interface AssistantAskResponse {
  session_id: string;
  language_code: string;
  detected_language?: string;
  code_switched?: boolean;
  bcp47_locale: string;
  answer_text: string;
  intent: string;
  assistant_mode_used?: string;
  follow_up_questions: string[];
  confidence_note: string;
  provider_used: string;
  data_classification?: string;
  sources?: string[];
  mandi_results?: MandiPriceItem[];
  mandi_meta?: AssistantMandiMeta | null;
  is_live_ai: boolean;
  created_at: string;
}

export interface VoiceProfileItem {
  voice_id: string;
  display_name: string;
  language_code: string;
  bcp47_locale: string;
  gender: string;
  accent: string;
  tone_description: string;
  default_pace: number;
  sample_greeting: string;
}

export interface SpeechSynthesizeResponse {
  audio_base64?: string | null;
  mime_type?: string | null;
  language_code: string;
  voice_id: string;
  provider_used: string;
  is_available: boolean;
  message: string;
}

export interface SpeechTranscribeResponse {
  transcript: string;
  detected_language: string;
  confidence?: number | null;
  provider_used: string;
  is_available: boolean;
}

export interface ConversationSummarizeResponse {
  summary: string;
  message_count: number;
  language_code: string;
  provider_used: string;
}

export interface ConversationMessageItem {
  id: string;
  session_id: string;
  role: "user" | "assistant";
  language_code: string;
  message_text: string;
  input_mode: string;
  intent?: string | null;
  follow_up_questions: string[];
  confidence_note?: string | null;
  data_classification?: string | null;
  mandi_results?: MandiPriceItem[];
  mandi_meta?: AssistantMandiMeta | null;
  created_at: string;
  pending_sync?: boolean;
}

export interface PossibleCause {
  name: string;
  likelihood: string;
  reasoning: string;
}

export interface CropDoctorCandidate {
  class_id: string;
  crop: string;
  disease_name: string;
  confidence: number;
  registry_id?: string | null;
}

export interface CropDoctorResponse {
  analysis_id: number;
  crop_type?: string | null;
  crop_age_days?: number | null;
  possible_causes: PossibleCause[];
  top_candidates: CropDoctorCandidate[];
  confidence_level: string;
  confidence_score: number;
  is_uncertain: boolean;
  is_healthy: boolean;
  unsupported_crop: boolean;
  uncertainty_reason?: string | null;
  follow_up_questions: string[];
  safe_next_steps: string[];
  prevention_guidance: string[];
  recommend_expert: boolean;
  disclaimer: string;
  provider_used: string;
  model_version?: string;
  inference_mode?: string;
  image_metadata?: {
    format?: string;
    width?: number;
    height?: number;
    size_bytes?: number;
  };
  is_live_ai: boolean;
  image_retained: boolean;
  image_quality_note?: string | null;
  created_at: string;
  from_cache?: boolean;
}

export interface DiseaseKnowledgeEntry {
  id: string;
  crop: string;
  disease_name: string;
  scientific_name?: string | null;
  common_symptoms: string;
  visual_symptoms: string;
  causes: string;
  favorable_conditions: string;
  preventive_measures: string[];
  safe_management_guidance: string;
  references: string[];
  dataset_source: string;
  model_supported: boolean;
}

export interface MandiPriceItem {
  commodity: string;
  variety?: string | null;
  grade?: string | null;
  market_name: string;
  district: string;
  state: string;
  min_price_inr: number;
  max_price_inr: number;
  modal_price_inr: number;
  price_per_kg_inr?: number | null;
  unit: string;
  price_date: string;
  data_source: string;
  source_status: string;
  is_live: boolean;
  is_demo: boolean;
}

export interface MandiPriceResponse {
  items: MandiPriceItem[];
  is_live: boolean;
  is_demo: boolean;
  status: string;
  data_source: string;
  notice: string;
  last_updated: string;
  total: number;
  page: number;
  page_size: number;
}

export interface MandiCompareResponse {
  commodity: string;
  state?: string | null;
  status: string;
  data_source: string;
  notice: string;
  highest_modal_market?: string | null;
  highest_modal_price_inr?: number | null;
  lowest_modal_price_inr?: number | null;
  price_spread_inr: number;
  markets: MandiPriceItem[];
  last_updated: string;
}

export interface MandiCommodityItem {
  commodity: string;
  record_count: number;
  latest_date: string;
}

export interface MandiMarketItem {
  market_name: string;
  district: string;
  state: string;
  latest_date: string;
}

export interface MandiSourceStatusItem {
  name: string;
  display_name: string;
  requires_personal_key: boolean;
  public_fallback_active: boolean;
  configured: boolean;
  circuit_breaker: Record<string, unknown>;
  notes: string;
}

export interface HourlyForecastItem {
  time: string;
  temperature_c: number;
  precipitation_probability_pct?: number | null;
  precipitation_mm: number;
  condition: string;
}

export interface ForecastDay {
  date: string;
  temp_max_c: number;
  temp_min_c: number;
  rain_mm: number;
  precipitation_probability_max_pct?: number | null;
  et0_mm?: number | null;
  condition: string;
}

export interface FarmingAlertItem {
  type: string;
  severity: string;
  title: string;
  message: string;
}

export interface GeocodedLocationItem {
  name: string;
  admin1?: string | null;
  admin2?: string | null;
  country?: string | null;
  latitude: number;
  longitude: number;
}

export interface WeatherResponse {
  location_name: string;
  latitude: number;
  longitude: number;
  temperature_c: number;
  apparent_temperature_c?: number | null;
  humidity_pct: number;
  wind_speed_kmh: number;
  wind_direction_deg?: number | null;
  wind_direction_cardinal?: string | null;
  rainfall_mm: number;
  precipitation_probability_pct?: number | null;
  condition: string;
  hourly_forecast: HourlyForecastItem[];
  forecast: ForecastDay[];
  farming_alerts: FarmingAlertItem[];
  data_source: string;
  is_live: boolean;
  is_cached: boolean;
  last_updated: string;
}

export interface IrrigationAdviceRequest {
  crop: string;
  soil_type: string;
  irrigation_method: string;
  growth_stage: string;
  location_name?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  language_code: string;
}

export interface IrrigationAdviceResponse {
  recommendation: string;
  action_status: string;
  next_window: string;
  estimated_water_note: string;
  reasons: string[];
  weather_considered?: Record<string, unknown> | null;
  water_saving_tips: string[];
  sufficient_info: boolean;
  missing_fields: string[];
  inputs_used?: Record<string, string | null | undefined>;
  formula_method?: string | null;
  calculated_estimate?: Record<string, number>;
  assumptions?: string[];
  limitations?: string[];
  data_classification?: DataClassification;
}

export interface KnowledgeArticle {
  id: string;
  category: string;
  category_label: string;
  title: string;
  summary: string;
  key_steps: string[];
  crops_applicable: string[];
  language_code: string;
  source: string;
  source_url?: string;
  data_classification?: DataClassification;
  updated_at: string;
}

export interface GovernmentScheme {
  id: string;
  name: string;
  short_name: string;
  ministry_or_state: string;
  category: string;
  summary: string;
  eligibility: string[];
  benefits: string[];
  required_documents: string[];
  application_steps: string[];
  official_url: string;
  source_url?: string;
  verification_status?: string;
  last_verified: string;
}

export interface ServiceDiagnosticItem {
  service_id: string;
  service_name: string;
  data_source: string;
  connection_status: string;
  last_successful_request?: string | null;
  last_successful_data_update?: string | null;
  last_error?: string | null;
  api_response_status?: string | null;
  cache_status: string;
  records_retrieved: number;
  extra_notes?: string | null;
  updated_at: string;
}

export interface ServerBookmarkItem {
  id: number;
  item_id: string;
  item_kind: "knowledge" | "scheme" | "disease";
  title: string;
  created_at: string;
}

export interface ServerSearchHistoryItem {
  id: number;
  feature: string;
  query_text: string;
  filters_json?: Record<string, unknown> | null;
  created_at: string;
}

export interface UserAlertItem {
  id: number;
  alert_type: string;
  severity: string;
  title: string;
  message: string;
  language_code: string;
  is_read: boolean;
  created_at: string;
}

export interface CropInfoItem {
  crop_key: string;
  name_en: string;
  name_te?: string | null;
  name_hi?: string | null;
  season: string;
  water_requirement_mm?: string | null;
  ideal_soil?: string | null;
  common_diseases: string[];
  cultivation_summary?: string | null;
}

export interface ReadinessResponse {
  status: string;
  version: string;
  database_backend: string;
  checks: {
    database: string;
    storage: string;
    ai_provider: string;
    weather_provider: string;
    market_provider: string;
    email_provider: string;
  };
  checked_at: string;
}

export interface EmailStatusResponse {
  email?: string | null;
  email_verified: boolean;
  provider_configured: boolean;
}

export interface EmailActionResponse {
  status: string;
  message: string;
  delivery_status?: string | null;
  cooldown_seconds?: number | null;
  expiry_minutes?: number | null;
  email_verified?: boolean | null;
}

export interface NotificationPreferences {
  advisories_enabled: boolean;
  announcements_enabled: boolean;
  feature_updates_enabled: boolean;
  account_updates_enabled: boolean;
  security_alerts_enabled: boolean;
}

export interface PendingSyncItem {
  id?: number;
  actionType: "profile_update" | "assistant_question" | "alert_read";
  payloadJson: string;
  createdAtEpochMs: number;
  retryCount: number;
}

export interface CacheEnvelope<T> {
  data: T;
  fromCache: boolean;
  cachedAtEpochMs?: number;
  cacheNotice?: string;
}
