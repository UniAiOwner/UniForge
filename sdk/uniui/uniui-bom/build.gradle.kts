plugins {
    `java-platform`
    `maven-publish`
}

dependencies {
    constraints {
        api(project(":uniui-tokens"))
        api(project(":uniui-components"))
        api(project(":uniui-runtime"))
        api(project(":uniui-shell"))
    }
}

publishing {
    publications {
        create<MavenPublication>("uniuiBom") {
            from(components["javaPlatform"])
            artifactId = "uniui-bom"
        }
    }
}
