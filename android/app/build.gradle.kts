plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
    alias(libs.plugins.kotlin.kapt)
}

val rawProdBaseUrl = (project.findProperty("AGRIVOICE_PROD_BASE_URL") as String?)
    ?.trim()
    ?.takeIf { it.isNotEmpty() }
    ?: System.getenv("AGRIVOICE_PROD_BASE_URL")?.trim()?.takeIf { it.isNotEmpty() }

val allowPlaceholderRelease = ((project.findProperty("AGRIVOICE_ALLOW_PLACEHOLDER_RELEASE") as String?)
    ?.trim()
    ?: System.getenv("AGRIVOICE_ALLOW_PLACEHOLDER_RELEASE")?.trim())
    ?.toBooleanStrictOrNull() ?: false

fun isPlaceholderOrUnsafeUrl(url: String?): Boolean {
    if (url.isNullOrBlank()) return true
    val lower = url.lowercase()
    return !lower.startsWith("https://") ||
        lower.contains(".example.") ||
        lower.contains("example.com") ||
        lower.contains("localhost") ||
        lower.contains("127.0.0.1") ||
        lower.contains("10.0.2.2")
}

val prodBaseUrl = rawProdBaseUrl ?: "https://api.agrivoice.example.com/"
val isPlaceholderProdUrl = isPlaceholderOrUnsafeUrl(rawProdBaseUrl)

gradle.taskGraph.whenReady {
    val runningReleasePackaging = allTasks.any { task ->
        task.name in setOf(
            "assembleRelease",
            "bundleRelease",
            "packageRelease",
            "packageReleaseBundle",
            "signReleaseBundle"
        )
    }
    if (runningReleasePackaging && isPlaceholderProdUrl) {
        if (!allowPlaceholderRelease) {
            throw GradleException(
                "Release build blocked: AGRIVOICE_PROD_BASE_URL is missing, non-HTTPS, or still a placeholder ($prodBaseUrl). " +
                    "Pass -PAGRIVOICE_PROD_BASE_URL=\"https://api.your-domain.com/\" with your deployed HTTPS backend URL " +
                    "(or -PAGRIVOICE_ALLOW_PLACEHOLDER_RELEASE=true ONLY for local release-signing verification)."
            )
        } else {
            logger.warn("WARNING: Building release artifact with placeholder URL '$prodBaseUrl' because AGRIVOICE_ALLOW_PLACEHOLDER_RELEASE=true was explicitly supplied.")
        }
    }
}

val allowReleaseCleartext = (project.findProperty("AGRIVOICE_ALLOW_CLEARTEXT") as String?)
    ?.toBooleanStrictOrNull() ?: false

val keystorePathProp = (project.findProperty("AGRIVOICE_KEYSTORE_PATH") as String?)?.trim()
    ?: System.getenv("AGRIVOICE_KEYSTORE_PATH")
val keystorePasswordProp = (project.findProperty("AGRIVOICE_KEYSTORE_PASSWORD") as String?)?.trim()
    ?: System.getenv("AGRIVOICE_KEYSTORE_PASSWORD")
val keyAliasProp = (project.findProperty("AGRIVOICE_KEY_ALIAS") as String?)?.trim()
    ?: System.getenv("AGRIVOICE_KEY_ALIAS")
val keyPasswordProp = (project.findProperty("AGRIVOICE_KEY_PASSWORD") as String?)?.trim()
    ?: System.getenv("AGRIVOICE_KEY_PASSWORD")
val hasReleaseSigning = !keystorePathProp.isNullOrBlank() &&
    !keystorePasswordProp.isNullOrBlank() &&
    !keyAliasProp.isNullOrBlank() &&
    !keyPasswordProp.isNullOrBlank() &&
    file(keystorePathProp).exists()

android {
    namespace = "com.agrivoice.ai"
    compileSdk = 34

    defaultConfig {
        applicationId = "com.agrivoice.ai"
        minSdk = 24
        targetSdk = 34
        versionCode = 1
        versionName = "1.0.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
        vectorDrawables {
            useSupportLibrary = true
        }
    }

    if (hasReleaseSigning) {
        signingConfigs {
            create("release") {
                storeFile = file(keystorePathProp!!)
                storePassword = keystorePasswordProp
                keyAlias = keyAliasProp
                keyPassword = keyPasswordProp
            }
        }
    }

    buildTypes {
        debug {
            // Emulator loopback for local FastAPI dev; editable in Profile & Settings
            buildConfigField("String", "DEFAULT_BASE_URL", "\"http://10.0.2.2:8000/\"")
            buildConfigField("boolean", "IS_PLACEHOLDER_BACKEND", "false")
            manifestPlaceholders["usesCleartextTraffic"] = "true"
        }
        release {
            buildConfigField("String", "DEFAULT_BASE_URL", "\"$prodBaseUrl\"")
            buildConfigField("boolean", "IS_PLACEHOLDER_BACKEND", isPlaceholderProdUrl.toString())
            manifestPlaceholders["usesCleartextTraffic"] = allowReleaseCleartext.toString()
            if (hasReleaseSigning) {
                signingConfig = signingConfigs.getByName("release")
            }
            isMinifyEnabled = false
            proguardFiles(
                getDefaultProguardFile("proguard-android-optimize.txt"),
                "proguard-rules.pro"
            )
        }
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    kotlinOptions {
        jvmTarget = "17"
    }

    buildFeatures {
        compose = true
        buildConfig = true
    }

    packaging {
        resources {
            excludes += "/META-INF/{AL2.0,LGPL2.1}"
        }
    }

    testOptions {
        unitTests.isReturnDefaultValues = true
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.ui)
    implementation(libs.androidx.ui.graphics)
    implementation(libs.androidx.ui.tooling.preview)
    implementation(libs.androidx.material3)
    implementation(libs.androidx.material.icons.extended)
    implementation(libs.androidx.navigation.compose)

    // Networking
    implementation(libs.retrofit)
    implementation(libs.retrofit.gson)
    implementation(libs.okhttp.logging)
    implementation(libs.gson)

    // Local persistence
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    kapt(libs.androidx.room.compiler)
    implementation(libs.androidx.datastore.preferences)

    // Coroutines & Images
    implementation(libs.kotlinx.coroutines.android)
    implementation(libs.coil.compose)

    // CameraX
    implementation(libs.androidx.camera.core)
    implementation(libs.androidx.camera.camera2)
    implementation(libs.androidx.camera.lifecycle)
    implementation(libs.androidx.camera.view)

    // Location, Background Sync & Offline ML
    implementation(libs.play.services.location)
    implementation(libs.androidx.work.runtime.ktx)
    implementation(libs.onnxruntime.android)

    debugImplementation(libs.androidx.ui.tooling)
    debugImplementation(libs.androidx.ui.test.manifest)

    // Unit Tests
    testImplementation(libs.junit)
    testImplementation(libs.kotlinx.coroutines.test)

    // Instrumentation Tests (Real Device / Firebase Test Lab)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.junit)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.ui.test.junit4)
}
