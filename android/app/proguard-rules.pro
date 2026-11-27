# Retrofit / OkHttp / Gson
-keepattributes Signature,InnerClasses,EnclosingMethod,*Annotation*
-keepclassmembers class com.agrivoice.ai.data.remote.** { *; }
-keep class com.agrivoice.ai.data.remote.** { *; }
-keepattributes RuntimeVisibleAnnotations,RuntimeVisibleParameterAnnotations

# Room entities and DAOs
-keep class * extends androidx.room.RoomDatabase
-keep class com.agrivoice.ai.data.local.** { *; }

# Coroutines
-keepnames class kotlinx.coroutines.internal.MainDispatcherFactory {}
-keepnames class kotlinx.coroutines.CoroutineExceptionHandler {}
