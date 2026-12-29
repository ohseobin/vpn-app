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
    // direct: 다운로드 페이지에서 받는 APK (자동 업데이트 포함). play: Play 스토어용.
    flavorDimensions += "dist"
    productFlavors {
        create("direct") { dimension = "dist"; buildConfigField("boolean", "PLAY", "false") }
        create("play") { dimension = "dist"; targetSdk = 36; buildConfigField("boolean", "PLAY", "true") }
    }
    buildFeatures { buildConfig = true }
    packaging { resources { excludes += "META-INF/versions/9/OSGI-INF/MANIFEST.MF" } }
    compileOptions { sourceCompatibility = JavaVersion.VERSION_17; targetCompatibility = JavaVersion.VERSION_17 }
    kotlinOptions { jvmTarget = "17" }
}
dependencies { implementation(files("libs/libv2ray.aar")); implementation("com.zaneschepke:amneziawg-android:2.3.7") }
