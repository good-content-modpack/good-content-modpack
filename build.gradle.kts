import org.gradle.api.tasks.testing.Test
import org.gradle.process.CommandLineArgumentProvider
plugins { kotlin("jvm") version "2.2.21" }
repositories { mavenCentral() }
java { toolchain.languageVersion.set(JavaLanguageVersion.of(17)) }
kotlin { jvmToolchain(17) }

dependencies {
    implementation("org.ow2.asm:asm-commons:9.7.1") // Check unchanged consumer bytecode without compiling it.
    implementation("com.fasterxml.jackson.core:jackson-databind:2.18.2")
    implementation("com.fasterxml.jackson.module:jackson-module-kotlin:2.18.2")
    testImplementation(platform("org.junit:junit-bom:5.11.4"))
    testImplementation("org.junit.jupiter:junit-jupiter")
}

// Shared native-free validation logic only; never add the Forge fixture's provider graph to unit tests.
tasks.compileTestJava {
    source(files(
        "test-support/forge/src/heatFixture/java/com/goodcontent/heattest/TrialBoundary.java",
        "test-support/forge/src/lineageFixture/java/com/goodcontent/lineagecheck/LineageFixtureBoundary.java",
        "test-support/forge/src/wildernessFixture/java/com/goodcontent/wilderness/SurveyOutput.java",
    ))
}

// Ordinary implementation-local checks. Neither runtime tier nor release depends on this task.
tasks.withType<Test>().configureEach {
    maxHeapSize = "1g"
    useJUnitPlatform()
    testLogging { events("passed", "failed"); exceptionFormat = org.gradle.api.tasks.testing.logging.TestExceptionFormat.FULL }
    val temp = layout.buildDirectory.dir("tmp/tests")
    systemProperty("java.io.tmpdir", temp.get().asFile.absolutePath)
    systemProperty("bc.repo.root", layout.projectDirectory.asFile.absolutePath)
    doFirst { temp.get().asFile.mkdirs() }
}

tasks.register<JavaExec>("startStopStress") {
    group = "verification"
    description = "Standalone dedicated-server restart stress; invoke through test.main.kts."
    dependsOn(tasks.classes)
    classpath = sourceSets.main.get().runtimeClasspath
    mainClass.set("com.goodcontent.tests.StartStopStressKt")
    args(layout.projectDirectory.asFile.absolutePath, providers.gradleProperty("stressServer").orElse("").get(),
        providers.gradleProperty("stressWorld").orElse("same").get(), providers.gradleProperty("stressMinutes").orElse("60").get(),
        providers.gradleProperty("stressTimeout").orElse("30").get())
}

tasks.register<JavaExec>("packSession") {
    group = "verification"
    description = "Runs one Smoke, Soak or separate Tele Soak session on existing packaged artifacts; invoke through test.main.kts."
    dependsOn(tasks.classes)
    classpath = sourceSets.main.get().runtimeClasspath
    mainClass.set("com.goodcontent.tests.PackSessionKt")
    args(layout.projectDirectory.asFile.absolutePath,
        providers.gradleProperty("sessionTier").orElse("smoke").get(),
        providers.gradleProperty("sessionMinutes").orElse("0").get(),
        providers.gradleProperty("sessionClient").orElse("").get(),
        providers.gradleProperty("sessionServer").orElse("").get(),
        providers.gradleProperty("sessionDiagnoseFrom").orElse("").get())
}

tasks.register<JavaExec>("prepareFreshDist") {
    group = "distribution"
    description = "Fresh release with explicitly selected optional runtime tiers; unselected tiers remain not_run."
    dependsOn(tasks.classes)
    classpath = sourceSets.main.get().runtimeClasspath
    mainClass.set("com.goodcontent.tests.release.ReleasePipelineKt")
    args(layout.projectDirectory.asFile.absolutePath,
        providers.gradleProperty("releaseJobs").orElse("2").get(),
        providers.gradleProperty("releaseSoakMinutes").orElse("0").get(),
        providers.gradleProperty("releaseUseBundledMods").orElse("false").get(),
        providers.gradleProperty("releaseRuntimeTiers").orElse("none").get())
    providers.gradleProperty("releaseFreshSourcePlan").orNull?.let { args(it) }
}

tasks.register<JavaExec>("validateFreshVisualTier") {
    group = "verification"
    description = "Validates a separate, optional independent in-world visual review for a packaged exact pair."
    dependsOn(tasks.classes)
    classpath = sourceSets.main.get().runtimeClasspath
    mainClass.set("com.goodcontent.tests.release.ReleasePipelineKt")
    val marker = providers.gradleProperty("releaseVisualPackage")
    val review = providers.gradleProperty("releaseVisualReview")
    val root = layout.projectDirectory.asFile.absolutePath
    argumentProviders.add(CommandLineArgumentProvider {
        listOf("--visual-tier", root,
            requireNotNull(marker.orNull) { "validateFreshVisualTier requires -PreleaseVisualPackage=FILE" },
            requireNotNull(review.orNull) { "validateFreshVisualTier requires -PreleaseVisualReview=FILE" })
    })
}

tasks.register<JavaExec>("finalizeFreshDist") {
    group = "distribution"
    description = "Finalizes an already sealed immutable fresh-source pair after independent approved human or agent in-world visual review; does not package or start a server."
    dependsOn(tasks.classes)
    classpath = sourceSets.main.get().runtimeClasspath
    mainClass.set("com.goodcontent.tests.release.ReleasePipelineKt")
    val marker = providers.gradleProperty("releaseVisualPending")
    val review = providers.gradleProperty("releaseVisualReview")
    val root = layout.projectDirectory.asFile.absolutePath
    argumentProviders.add(CommandLineArgumentProvider {
        listOf("--finalize-visual", root,
            requireNotNull(marker.orNull) { "finalizeFreshDist requires -PreleaseVisualPending=FILE" },
            requireNotNull(review.orNull) { "finalizeFreshDist requires -PreleaseVisualReview=FILE" })
    })
}
