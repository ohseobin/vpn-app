plugins { id("com.android.application"); id("org.jetbrains.kotlin.android") }
android {
    namespace = "app.bluepine"
    compileSdk = 36
    defaultConfig {
        applicationId = "app.bluepine"
        minSdk = 24
        targetSdk = 35
        versionCode = (System.getenv("GITHUB_RUN_NUMBER") ?: "1").toInt()
        versionName = "1.${System.getenv("GITHUB_RUN_NUMBER") ?: "0"}"
        ndk { abiFilters += "arm64-v8a" }
        buildConfigField("String", "API", "\"https://bluepine-note.duckdns.org:8443\"")
    }
    buildFeatures { buildConfig = true }
    packaging { resources { excludes += "META-INF/versions/9/OSGI-INF/MANIFEST.MF" } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
dependencies { implementation(files("libs/libv2ray.aar")); implementation("com.zaneschepke:amneziawg-android:2.3.7") }
