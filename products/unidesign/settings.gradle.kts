pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories { google(); mavenCentral() }
}
rootProject.name = "UniDesign"
include(":app")
includeBuild("../../sdk/uniui") {
    dependencySubstitution {
        substitute(module("dev.uniforge.uniui:uniui-bom")).using(project(":uniui-bom"))
        substitute(module("dev.uniforge.uniui:uniui-tokens")).using(project(":uniui-tokens"))
        substitute(module("dev.uniforge.uniui:uniui-components")).using(project(":uniui-components"))
        substitute(module("dev.uniforge.uniui:uniui-runtime")).using(project(":uniui-runtime"))
        substitute(module("dev.uniforge.uniui:uniui-shell")).using(project(":uniui-shell"))
    }
}
