pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "uniui"

include(":uniui-bom")
include(":uniui-tokens")
include(":uniui-components")
include(":uniui-runtime")
include(":uniui-shell")
