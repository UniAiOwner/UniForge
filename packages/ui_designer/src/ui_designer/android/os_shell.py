"""WS-11: Android OS Shell, Manifest & Build Project Generator."""

from __future__ import annotations

from typing import List, Tuple

from ui_designer.android.ir import AndroidShellIR, AndroidTargetConfig, ProjectMode
from ui_designer.android.validation import escape_xml_text


class OsShellGenerator:
    """Generates MainActivity, AppShell, AndroidManifest.xml, and optional Gradle project files."""

    def emit_files(
        self,
        shell: AndroidShellIR,
        app_pascal: str,
        target: AndroidTargetConfig,
    ) -> Tuple[Tuple[str, str], ...]:
        """Emit OS shell Kotlin, manifest, and (for NEW mode) Gradle build files."""
        pkg = shell.package_name
        flag_sec_import = "import android.view.WindowManager\n" if shell.sensitive_flag_secure else ""
        flag_sec_call = (
            "        window.setFlags(WindowManager.LayoutParams.FLAG_SECURE, WindowManager.LayoutParams.FLAG_SECURE)\n"
            if shell.sensitive_flag_secure
            else ""
        )
        splash_import = "import androidx.core.splashscreen.SplashScreen.Companion.installSplashScreen\n" if shell.splash_enabled else ""
        splash_call = "        installSplashScreen()\n" if shell.splash_enabled else ""

        main_activity = "\n".join(
            [
                f"package {pkg}",
                "",
                "import android.os.Bundle",
                flag_sec_import.rstrip("\n"),
                "import androidx.activity.ComponentActivity",
                "import androidx.activity.compose.setContent",
                "import androidx.activity.enableEdgeToEdge",
                splash_import.rstrip("\n"),
                f"import {pkg}.app.AppShell",
                "",
                "class MainActivity : ComponentActivity() {",
                "    override fun onCreate(savedInstanceState: Bundle?) {",
                splash_call.rstrip("\n"),
                "        enableEdgeToEdge()",
                "        super.onCreate(savedInstanceState)",
                flag_sec_call.rstrip("\n"),
                "        setContent {",
                "            AppShell()",
                "        }",
                "    }",
                "}",
                "",
            ]
        )

        app_shell = "\n".join(
            [
                f"package {pkg}.app",
                "",
                "import androidx.compose.runtime.Composable",
                f"import {pkg}.adaptive.AutoAdaptiveProvider",
                f"import {pkg}.design.{app_pascal}Theme",
                f"import {pkg}.navigation.AppNavigation",
                "",
                "@Composable",
                "fun AppShell() {",
                f"    {app_pascal}Theme {{",
                "        AutoAdaptiveProvider {",
                "            AppNavigation()",
                "        }",
                "    }",
                "}",
                "",
            ]
        )

        perm_lines = [
            f'    <uses-permission android:name="{escape_xml_text(p)}" />'
            for p in sorted(set(shell.permissions))
        ]
        if "android.permission.CAMERA" in shell.permissions:
            perm_lines.append('    <uses-feature android:name="android.hardware.camera" android:required="false" />')
        manifest_xml = "\n".join(
            [
                '<?xml version="1.0" encoding="utf-8"?>',
                '<manifest xmlns:android="http://schemas.android.com/apk/res/android">',
                *perm_lines,
                "    <application",
                f'        android:label="{escape_xml_text(shell.app_name)}"',
                '        android:supportsRtl="true">',
                "        <activity",
                '            android:name=".MainActivity"',
                '            android:exported="true">',
                "            <intent-filter>",
                '                <action android:name="android.intent.action.MAIN" />',
                '                <category android:name="android.intent.category.LAUNCHER" />',
                "            </intent-filter>",
                "        </activity>",
                "    </application>",
                "</manifest>",
                "",
            ]
        )

        java_base = f"app/src/main/java/{pkg.replace('.', '/')}"
        files: List[Tuple[str, str]] = [
            (f"{java_base}/MainActivity.kt", main_activity),
            (f"{java_base}/app/AppShell.kt", app_shell),
            ("app/src/main/AndroidManifest.xml", manifest_xml),
        ]

        if target.mode == ProjectMode.NEW:
            files.extend(self._emit_gradle_project(shell, target))
        return tuple(files)

    def _emit_gradle_project(self, shell: AndroidShellIR, target: AndroidTargetConfig) -> List[Tuple[str, str]]:
        settings = "\n".join(
            [
                "pluginManagement {",
                "    repositories {",
                "        mavenLocal()",
                "        google()",
                "        mavenCentral()",
                "        gradlePluginPortal()",
                "    }",
                "}",
                "dependencyResolutionManagement {",
                "    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)",
                "    repositories {",
                "        mavenLocal()",
                "        google()",
                "        mavenCentral()",
                "    }",
                "}",
                f'rootProject.name = "{escape_xml_text(shell.app_name)}"',
                'include(":app")',
                "",
            ]
        )
        root_build = "\n".join(
            [
                "plugins {",
                f'    id("com.android.application") version "{target.agp_version}" apply false',
                f'    id("org.jetbrains.kotlin.android") version "{target.kotlin_version}" apply false',
                f'    id("org.jetbrains.kotlin.plugin.compose") version "{target.kotlin_version}" apply false',
                "}",
                "",
            ]
        )
        camera_deps = (
            [
                '    implementation("androidx.camera:camera-core:1.4.1")',
                '    implementation("androidx.camera:camera-camera2:1.4.1")',
                '    implementation("androidx.camera:camera-lifecycle:1.4.1")',
                '    implementation("androidx.camera:camera-view:1.4.1")',
                '    implementation("com.google.mlkit:barcode-scanning:17.3.0")',
            ]
            if "android.permission.CAMERA" in shell.permissions
            else []
        )
        app_build = "\n".join(
            [
                "plugins {",
                '    id("com.android.application")',
                '    id("org.jetbrains.kotlin.android")',
                '    id("org.jetbrains.kotlin.plugin.compose")',
                "}",
                "",
                "android {",
                f'    namespace = "{shell.package_name}"',
                f"    compileSdk = {shell.compile_sdk}",
                "    defaultConfig {",
                f'        applicationId = "{shell.application_id}"',
                f"        minSdk = {shell.min_sdk}",
                f"        targetSdk = {shell.target_sdk}",
                "        versionCode = 1",
                '        versionName = "1.0.0"',
                "    }",
                "    compileOptions {",
                "        sourceCompatibility = JavaVersion.VERSION_17",
                "        targetCompatibility = JavaVersion.VERSION_17",
                "    }",
                "    kotlinOptions {",
                '        jvmTarget = "17"',
                "    }",
                "    buildFeatures { compose = true }",
                "}",
                "",
                "dependencies {",
                f'    implementation(platform("androidx.compose:compose-bom:{target.compose_bom_version}"))',
                '    implementation(platform("dev.uniforge.uniui:uniui-bom:0.1.0-SNAPSHOT"))',
                '    implementation("dev.uniforge.uniui:uniui-tokens")',
                '    implementation("dev.uniforge.uniui:uniui-components")',
                '    implementation("dev.uniforge.uniui:uniui-runtime")',
                '    implementation("dev.uniforge.uniui:uniui-shell")',
                '    implementation("androidx.activity:activity-compose:1.11.0")',
                '    implementation("androidx.compose.material3:material3")',
                '    implementation("androidx.navigation:navigation-compose:2.8.3")',
                '    implementation("androidx.core:core-splashscreen:1.0.1")',
                *camera_deps,
                "}",
                "",
            ]
        )
        props = "org.gradle.jvmargs=-Xmx2048m\nandroid.useAndroidX=true\n"
        strings = (
            '<?xml version="1.0" encoding="utf-8"?>\n'
            "<resources>\n"
            f'    <string name="app_name">{escape_xml_text(shell.app_name)}</string>\n'
            "</resources>\n"
        )
        return [
            ("settings.gradle.kts", settings),
            ("build.gradle.kts", root_build),
            ("gradle.properties", props),
            ("app/build.gradle.kts", app_build),
            ("app/src/main/res/values/strings.xml", strings),
        ]
