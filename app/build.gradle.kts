plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
android {
    namespace = "app.bluepine"
    compileSdk = 35
    defaultConfig {
        applicationId = "app.bluepine"
        minSdk = 24
        targetSdk = 35
        versionCode = 1
        versionName = "0.1"
        ndk { abiFilters += "arm64-v8a" }
        buildConfigField("String", "API", "\"https://bluepine-note.duckdns.org:8443\"")
    }
    buildFeatures { buildConfig = true }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
dependencies { implementation(files("libs/libv2ray.aar")) }
