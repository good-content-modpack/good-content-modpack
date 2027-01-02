package com.goodcontent.tests.release

import com.goodcontent.tests.Hashes
import com.goodcontent.tests.CandidateLocator
import com.goodcontent.tests.CandidatePair
import com.goodcontent.tests.TELE_SOAK_MIN_SPACING_BLOCKS
import com.goodcontent.tests.DIMENSION_SWEEP
import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import com.fasterxml.jackson.module.kotlin.readValue
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.nio.file.attribute.BasicFileAttributes
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.concurrent.Callable
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.Future
import java.util.concurrent.TimeUnit
import java.util.jar.JarEntry
import java.util.jar.JarFile
import java.util.jar.JarOutputStream
import kotlin.io.path.createDirectories
import kotlin.io.path.exists
import kotlin.io.path.name
import kotlin.io.path.readText

internal const val PARTICLE_CLIENT_JAR = "first-person-particle-culling-1.0.0.jar"

data class ActiveMod(
    val repository: String,
    val modId: String,
    val artifact: String,
    val tasks: List<String>,
    val dependsOn: List<String> = emptyList(),
)

data class ActiveModManifest(val schema: String, val mods: List<ActiveMod>)
data class BuiltMod(val definition: ActiveMod, val commit: String, val jar: Path, val sha256: String, val mode: String)
data class SourceUpdate(
    val repository: String,
    val artifact: String,
    val localCommit: String,
    val bundledCommit: String?,
    val status: String,
    val productionFingerprint: String? = null,
)

private val mapper = jacksonObjectMapper()
private data class ModInputs(
    val testTrees: Set<String>, val metadata: Set<String>, val verificationOnly: Map<String, Set<String>>,
    val productionOnly: Map<String, Set<String>>, val typedProviders: Set<String>, val lineageProviders: List<String>,
)
private val modInputs: ModInputs by lazy {
    requireNotNull(ActiveMod::class.java.getResourceAsStream("/pt-mod-inputs.json")).use { mapper.readValue<ModInputs>(it) }
}
private const val SOURCE_METADATA_ENTRY = "META-INF/better-content-source.properties"
private const val SOURCE_METADATA_SCHEMA = "bc.custom_mod_source.v1"
private const val RETIRED_COOKING_ARTIFACT = "better-cooking-0.1.0.jar"
private const val PINNED_KC_SHA256 = "18748b04e951ba42b6850716c16e315d4cc8b33a6f7b76e3d9f1c27b74fdd8c9"
private const val SPICE_PLACED_EVENT = "com/goodcontent/spicesandseasoning/api/event/NativePlacedServingEvent.class"
private const val WATER_DRINK_EVENT = "com/goodcontent/watercollection/api/NativeDrinkProducedEvent.class"
private fun pinnedKaleidoscopeJar(): Path = Path.of(System.getProperty("user.home"),
    ".cache/bc/packwiz-downloads/mods/kaleidoscopecookery-1.7.0-forge-mc1.20.1.jar")
private fun requirePinnedKaleidoscopeJar(): Path = pinnedKaleidoscopeJar().also {
    require(Files.isRegularFile(it) && Hashes.sha256(it) == PINNED_KC_SHA256) {
        "pinned KC 1.7.0 source input is missing or changed"
    }
}
private fun requiredTypedClasses(workspace: Path, repository: String, marker: String): Path =
    workspace.resolve("mod_source/$repository/build/classes/java/main").also {
        require(Files.isRegularFile(it.resolve(marker))) {
            "fresh $repository typed source output missing $marker"
        }
    }

private fun requireReleaseMutex(root: Path) {
    require(!System.getenv("BC_PACK_TEST_LOCK_TOKEN").isNullOrBlank()) { "invoke release.main.kts with the runtime mutex" }
    val status = ProcessBuilder(root.resolve("pack-test-lock.main.kts").toString(), "verify", "release")
        .directory(root.toFile()).inheritIO().start().waitFor()
    check(status == 0) { "release has no matching live pack-test lock owner (status $status)" }
}

fun main(args: Array<String>) {
    if (args.firstOrNull() == "--visual-tier") {
        require(args.size == 4) { "usage: ReleasePipeline --visual-tier ROOT PACKAGE_READY REVIEW" }
        validateStandaloneVisualTier(Path.of(args[1]).toAbsolutePath().normalize(), Path.of(args[2]), Path.of(args[3]))
        return
    }
    if (args.firstOrNull() == "--finalize-visual") {
        require(args.size == 4) { "usage: ReleasePipeline --finalize-visual ROOT PENDING REVIEW" }
        finalizeVisualRelease(Path.of(args[1]).toAbsolutePath().normalize(), Path.of(args[2]), Path.of(args[3]))
        return
    }
    require(args.size in 5..6) { "usage: ReleasePipeline ROOT JOBS SOAK_MINUTES USE_BUNDLED_MODS RUNTIME_TIERS [FRESH_SOURCE_PLAN]" }
    val root = Path.of(args[0]).toAbsolutePath().normalize()
    val producerId = releaseProducerId(System.getenv())
    val jobs = args[1].toInt()
    val obsoleteSoakMinutes = args[2].toInt()
    val useBundledMods = args[3].toBooleanStrict()
    val tiers = ReleaseTierSelection.parse(args[4], obsoleteSoakMinutes)
    require(jobs in 1..4) { "release jobs must be between 1 and 4" }
    requireReleaseMutex(root)
    if (args.size == 6) {
        require(!useBundledMods) { "fresh-source release cannot use bundled inputs" }
        runFreshSourceRelease(root, jobs, Path.of(args[5]), tiers, producerId)
        return
    }
    require(!useBundledMods) {
        "Cooking-retired pack requires rebuilt typed Water/Spice/Heat providers; old bundled generation is not a source release"
    }
    val workspace = root.parent
    val manifest: ActiveModManifest = mapper.readValue(root.resolve("gradle/active-custom-mods.json").toFile())
    require(manifest.schema == "bc.active_custom_mods.v1") { "unexpected active-mod manifest schema" }
    require(manifest.mods.isNotEmpty()) { "active-mod manifest must contain at least one mod" }
    val repositories = manifest.mods.map { it.repository }.toSet()
    require(repositories.size == manifest.mods.size) { "duplicate repository in active-mod manifest" }
    require(manifest.mods.map { it.modId }.toSet().size == manifest.mods.size) { "duplicate mod ID in active-mod manifest" }
    require(manifest.mods.map { it.artifact }.toSet().size == manifest.mods.size &&
        manifest.mods.all { it.artifact.matches(Regex("[a-zA-Z0-9_.+-]+\\.jar")) }) { "unsafe or duplicate active-mod artifact name" }
    require(manifest.mods.none { it.repository == "better-cooking" || it.modId == "better_cooking" }) {
        "retired Cooking must not enter the next source release"
    }
    requireTypedProviderOrder(manifest.mods)
    manifest.mods.forEach { mod ->
        require(mod.repository !in mod.dependsOn) { "${mod.repository} cannot depend on itself" }
        require(mod.dependsOn.all { it in repositories }) { "${mod.repository} has an unknown release dependency" }
    }

    val runId = System.getenv("BC_TEST_RUN_ID")?.takeIf { it.isNotBlank() }
        ?: DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss'Z'").withZone(ZoneOffset.UTC)
            .format(Instant.now()) + "-" + ProcessHandle.current().pid()
    requireReleaseRunId(runId)
    val evidence = root.resolve("generated/test-evidence/$runId/release").also { it.createDirectories() }
    val staging = evidence.resolve("staged-jars").also { it.createDirectories() }
    val smokeEvidence = root.resolve("generated/test-evidence/$runId/smoke/run.json")
    require(!smokeEvidence.exists()) { "refusing pre-existing Smoke evidence: $smokeEvidence" }
    val forceRebuildAll = System.getenv("BC_RELEASE_FORCE_REBUILD_ALL") == "1"
    require(!forceRebuildAll || !useBundledMods) { "force-rebuild requires source-aware release" }
    val compileFixtures = if (useBundledMods) null else System.getenv("BC_RELEASE_COMPILE_FIXTURE_DIR")?.let {
        require(it.isNotBlank()) { "BC_RELEASE_COMPILE_FIXTURE_DIR must not be blank" }
        Path.of(it).toAbsolutePath().normalize()
    }
    val ptVersions = System.getenv("GC_PT_VERSIONS")?.let { file ->
        mapper.readValue<Map<String, String>>(Path.of(file).toFile()).also { versions ->
            require(versions.keys == repositories && versions.values.all { it.matches(Regex("[0-9]+\\.[0-9]+\\.[0-9]+")) })
        }
    }
    val diagnostic = System.getenv("GC_PT_PROVIDER_ONLY") == "1"
    require(!diagnostic || (!useBundledMods && ptVersions == null && tiers.tiers.isEmpty()))
    // PT owns selection. Never expand it via dependency edges or label changes.
    val ptSelection = System.getenv("GC_PT_SELECTION")
    require((ptSelection != null) == (diagnostic || ptVersions != null)) { "missing or unexpected PT provider selection" }
    val standalone = ptSelection == null && !forceRebuildAll
    val providerTool = listOf("python3", "-B", root.resolve("scripts/pt_provider_io.py").toString())
    val privateInputs = evidence.resolve("standalone")
    if (standalone) runLogged(root, providerTool + listOf("select", evidence.toString()), evidence.resolve("provider-selection.log"))
    val inputRoot = if (standalone) privateInputs.resolve("good-content-modpack") else root
    val decisionPath = if (standalone) privateInputs.resolve("provider-selection.json") else ptSelection?.let { Path.of(it) }
    val selection = decisionPath?.let { file ->
        mapper.readValue<Map<String, Map<String, String>>>(file.toFile()).also {
            require(it.keys == repositories) { "incomplete provider decisions" }
        }
    }
    val providers = seedProviderStaging(inputRoot.resolve("mods"), staging, compileFixtures)
    Files.writeString(evidence.resolve("provider-inputs.tsv"), providers.joinToString("\n", postfix = "\n") {
        "${it.name}\t${Hashes.sha256(it)}"
    })
    val sourceUpdates = manifest.mods.map { mod ->
        if (useBundledMods) SourceUpdate(mod.repository, mod.artifact, "not-inspected",
            readSourceCommit(root.resolve("mods").resolve(mod.artifact), mod), "bundled-input")
        else inspectSourceUpdate(inputRoot, workspace, mod).let { update ->
            val decision = selection?.getValue(mod.repository)
            when {
                decision != null -> selectedUpdate(inputRoot, mod, update, decision, ptVersions?.get(mod.repository), forceRebuildAll)
                forceRebuildAll -> update.copy(status = "forced-rebuild")
                else -> update
            }
        }
    }
    val sourceUpdatesByRepository = sourceUpdates.associateBy { it.repository }
    Files.writeString(
        evidence.resolve("source-updates.tsv"),
        sourceUpdates.joinToString("\n", postfix = "\n") {
            listOf(it.repository, it.artifact, it.status, it.localCommit, it.bundledCommit ?: "-").joinToString("\t")
        },
    )
    println("custom source revision check: " + sourceUpdates.groupingBy { it.status }.eachCount().toSortedMap())

    if (!useBundledMods) {
        withReleaseDependencyWarmup(root, runId) { dir ->
            runLogged(root, packageResolveCommand(root, dir), evidence.resolve("dependency-cache.log"))
        }
    }

    val built = mutableListOf<BuiltMod>()
    if (useBundledMods) manifest.mods.forEach { mod ->
        val jar = staging.resolve(mod.artifact)
        require(Files.isRegularFile(jar) && jarDeclaresMod(jar, mod.modId)) { "missing or misidentified bundled runtime input: ${mod.artifact}" }
        built += BuiltMod(mod, readSourceCommit(jar, mod) ?: "unknown", jar, Hashes.sha256(jar), "bundled-input")
    }
    val failures = mutableListOf<String>()
    val pending = (if (useBundledMods) emptyMap() else manifest.mods.associateBy { it.repository }).toMutableMap()
    val unavailable = mutableSetOf<String>()
    while (pending.isNotEmpty()) {
        val blocked = pending.values.filter { mod -> mod.dependsOn.any { it in unavailable } }
        if (blocked.isNotEmpty()) {
            blocked.forEach { mod ->
                failures += "${mod.repository}: blocked by ${mod.dependsOn.filter { it in unavailable }}"
                unavailable += mod.repository
                pending.remove(mod.repository)
            }
            continue
        }
        val completed = built.map { it.definition.repository }.toSet()
        val ready = pending.values.filter { mod -> mod.dependsOn.all { it in completed } }
        require(ready.isNotEmpty()) { "active-mod release dependencies contain a cycle: ${pending.keys.sorted()}" }
        val privateOutputs = Files.createTempDirectory(evidence, "mod-wave-")
        val width = if (ptVersions == null) jobs else System.getenv("GC_PT_WORKERS")?.toInt() ?: jobs
        val completedWave = withReleaseWorkers(Executors.newFixedThreadPool(minOf(width, ready.size))) { wave ->
            val futures = ready.associateWith { mod ->
                wave.submit {
                    val decision = selection?.getValue(mod.repository)
                    val result = build(root, workspace, evidence, staging, privateOutputs, mod,
                        sourceUpdatesByRepository.getValue(mod.repository), ptVersion = ptVersions?.get(mod.repository),
                        reproduce = decision?.get("reproduce"), inputRoot = inputRoot)
                    // Checkpoint each validated private output immediately. Siblings may still be
                    // running; the ordinary wave barrier remains the only way to publish inputs.
                    if (result.mode == "rebuilt" && decision != null && decision["reproduce"] == null && !forceRebuildAll) {
                        runLogged(root, providerTool + listOf("checkpoint", evidence.toString(), mod.repository,
                            result.sha256, privateOutputs.name), evidence.resolve("checkpoint-${mod.repository}.log"))
                    }
                    result
                }
            }
            futures.mapNotNull { (mod, future) ->
                try {
                    future.get()
                } catch (error: java.util.concurrent.ExecutionException) {
                    if (error.cause is InterruptedException || error.cause is Error) throw error
                    unavailable += mod.repository
                    failures += "${mod.repository}: ${error.cause?.message ?: error.message}"
                    null
                }
            }
        }
        built += publishProviderWave(staging, privateOutputs, completedWave)
        ready.forEach { pending.remove(it.repository) }
    }
    if (failures.isNotEmpty()) Files.writeString(evidence.resolve("failures.txt"), failures.joinToString("\n", postfix = "\n"))
    require(failures.isEmpty()) { "custom-mod validation failed; nothing was deployed:\n${failures.joinToString("\n")}" }

    if (selection != null) checkProviderLinkage(built, selection)
    sourceUpdates.filter { it.productionFingerprint != null }.forEach { update ->
        require(productionFingerprint(workspace.resolve("mod_source").resolve(update.repository)) == update.productionFingerprint) {
            "production inputs changed while staging: ${update.repository}; retry after edits settle"
        }
    }
    val modsDirectory = root.resolve("mods")
    built.forEach { item ->
        Files.list(modsDirectory).use { stream ->
            stream.filter { it.name.endsWith(".jar") && jarDeclaresMod(it, item.definition.modId) }
                .forEach { existing -> if (existing.fileName.toString() != item.definition.artifact) Files.delete(existing) }
        }
        Files.copy(item.jar, modsDirectory.resolve(item.definition.artifact), StandardCopyOption.REPLACE_EXISTING)
    }
    manifest.mods.forEach { mod ->
        val deployed = modsDirectory.resolve(mod.artifact)
        require(Files.isRegularFile(deployed) && jarDeclaresMod(deployed, mod.modId)) {
            "deployment lost or misidentified ${mod.artifact}"
        }
    }
    retireCookingForNextRelease(root, evidence)

    runLogged(root, listOf("packwiz", "refresh"), evidence.resolve("packwiz-refresh.log"))
    runLogged(root, listOf("git", "diff", "--check"), evidence.resolve("diff-check.log"))
    if (diagnostic) {
        mapper.writeValue(root.parent.resolve("diagnostic-providers.json").toFile(), built.associate {
            it.definition.repository to mapOf("commit" to it.commit, "sha256" to it.sha256, "mode" to it.mode)
        })
        return
    }
    val previousReleases = releaseDirectories(root)
    runLogged(root, listOf(root.resolve("dist.sh").toString()), evidence.resolve("dist.log"))
    val candidates = locateNewRelease(root, previousReleases)
    requireRetiredCookingAbsent(candidates)
    val ready = candidates.release.resolve("ready.json")
    require(!ready.exists()) { "new packaged release unexpectedly has a ready marker" }
    val members = validateOrdinaryReleaseMembers(candidates, built)
    val provenance = mapOf(
        "schema" to "bc.fresh_dist_provenance.v1",
        "producer_id" to producerId,
        "created_at" to Instant.now().toString(),
        "runtime_tiers" to tiers.tiers,
        "runtime_inputs" to if (useBundledMods) "bundled" else "source-aware",
        "obsolete_soak_minutes" to obsoleteSoakMinutes,
        "candidates" to mapOf(
            "client" to candidates.client.toString(),
            "client_sha256" to candidates.clientSha256,
            "server" to candidates.server.toString(),
            "server_sha256" to candidates.serverSha256,
        ),
        "source_updates" to sourceUpdates.map {
            mapOf(
                "repository" to it.repository,
                "artifact" to it.artifact,
                "status" to it.status,
                "local_commit" to it.localCommit,
                "bundled_commit" to it.bundledCommit,
                "production_fingerprint" to it.productionFingerprint,
            )
        },
        "mods" to built.sortedBy { it.definition.repository }.map {
            mapOf(
                "repository" to it.definition.repository,
                "mod_id" to it.definition.modId,
                "commit" to it.commit,
                "artifact" to it.definition.artifact,
                "sha256" to it.sha256,
                "mode" to it.mode,
            )
        },
    )
    mapper.writerWithDefaultPrettyPrinter().writeValue(evidence.resolve("provenance.json").toFile(), provenance)
    val inventory = evidence.resolve("archive-members.json")
    writeNewJson(inventory, mapOf("schema" to "bc.archive_members.v1", "candidates" to candidates.document(),
        "members" to members))
    ReleaseMarkers.packageReady(candidates, runId, evidence.resolve("provenance.json"), inventory, tiers)
    val started = Instant.now()
    val passed = linkedMapOf<String, ValidatedRuntimeReceipt>()
    val failed = linkedMapOf<String, String>()
    try {
        runIndependentTiers(tiers, passed, failed, { requireStableCandidates(candidates) }) { tier ->
            val command = listOf(root.resolve("test.main.kts").toString(), tier,
                "--client", candidates.client.toString(), "--server", candidates.server.toString())
            runLogged(root, command, evidence.resolve("$tier.log"), mapOf(
                "BC_TEST_RUN_ID" to runId, "BC_PACK_TEST_ROOT" to root.toString()))
            requireStableCandidates(candidates)
            val receipt = root.resolve("generated/test-evidence/$runId/$tier/run.json")
            when (tier) {
                "tele-soak" -> validateTeleSoakReceipt(receipt, runId, candidates, started)
                "overworld-tele-soak" -> validateOverworldTeleSoakReceipt(receipt, runId, candidates, started)
                else -> validateSmokeEvidence(receipt, runId, candidates, started, tier)
            }
        }
        if ("smoke" in passed) ReleaseMarkers.ready(candidates, runId, tiers, passed)
        ReleaseMarkers.result(evidence, runId, tiers, passed, null)
    } catch (error: Exception) {
        ReleaseMarkers.result(evidence, runId, tiers, passed, error.message ?: error.toString(), failed)
        throw error
    }
    println("release package: ${candidates.release.resolve("package-ready.json")}")
    if ("smoke" in passed) println("release Smoke-ready: $ready")
    println("release evidence: $evidence")
}

internal fun releaseDirectories(root: Path): Set<Path> {
    val dist = root.resolve("dist")
    if (!Files.isDirectory(dist)) return emptySet()
    return Files.list(dist).use { paths ->
        paths.filter { Files.isDirectory(it, java.nio.file.LinkOption.NOFOLLOW_LINKS) }
            .map { it.toAbsolutePath().normalize() }.toList().toSet()
    }
}

internal fun locateNewRelease(root: Path, previous: Set<Path>): CandidatePair {
    val created = releaseDirectories(root) - previous
    require(created.size == 1) { "packaging must create exactly one new release directory: $created" }
    val release = created.single()
    val client = release.resolve("client/good-content.zip")
    val server = release.resolve("server/good-content.zip")
    require(Files.isRegularFile(client) && Files.isRegularFile(server)) { "new release has an incomplete ZIP pair: $release" }
    return CandidateLocator.locate(client, server)
}

internal data class RuntimeJarBuild(val task: String, val output: Path, val environment: Map<String, String>)

private fun runtimeJarOutput(repository: Path, mod: ActiveMod): Path = repository.resolve("build/libs").resolve(mod.artifact)

internal fun runtimeJarBuild(repository: Path, evidence: Path, mod: ActiveMod): RuntimeJarBuild {
    val abyssal = mod.repository == "underwater-city-dimension"
    return RuntimeJarBuild(if (abyssal) "jar" else "stageRuntimeJar", runtimeJarOutput(repository, mod),
        if (abyssal) mapOf("ABYSSAL_WORK_ROOT" to evidence.resolve("abyssal-runtime").toAbsolutePath().normalize().toString())
        else emptyMap())
}

internal fun selectedUpdate(root: Path, mod: ActiveMod, update: SourceUpdate, decision: Map<String, String>,
                            version: String?, force: Boolean): SourceUpdate {
    val mode = decision.getValue("mode")
    require(decision["sourceCommit"] == null || decision["sourceCommit"] == update.localCommit) {
        "source changed after provider selection: ${mod.repository}"
    }
    if (mode == "build") {
        require(decision["commit"] == update.localCommit) { "wrong build revision: ${mod.repository}" }
        return update.copy(status = if (update.status == "same") "forced-rebuild" else update.status)
    }
    val jar = root.resolve("mods").resolve(mod.artifact)
    require(!force && mode in setOf("sealed", "cached") && update.bundledCommit != null &&
        decision["commit"] == update.bundledCommit && decision["sha256"] == Hashes.sha256(jar)) {
        "unverified reuse: ${mod.repository}"
    }
    // The signed Git-tree selection covers historic JARs whose fingerprint schema predates this policy.
    val restamp = version != null && (mode == "cached" ||
        readSourceProperties(jar, mod)?.getProperty("pt_version") != version)
    return update.copy(status = if (restamp) "restamp" else "same")
}

internal fun providerGradleFlags(init: String?, offline: Boolean, force: Boolean): List<String> =
    // --no-daemon alone still leaves KotlinCompileDaemon outside the build JVM.
    listOf("--no-daemon", "--max-workers=2", "-Pkotlin.compiler.execution.strategy=in-process") +
        (init?.let { listOf("-I", it) } ?: emptyList()) +
        (if (offline) listOf("--offline") else emptyList()) +
        (if (force) listOf("--no-build-cache", "--rerun-tasks") else emptyList())

internal fun build(
    root: Path,
    workspace: Path,
    evidence: Path,
    staging: Path,
    privateOutputs: Path,
    mod: ActiveMod,
    sourceUpdate: SourceUpdate,
    nativeLock: Path = Path.of(System.getProperty("user.home"), ".tmp", "better-content-gradle.lock"),
    ptVersion: String? = null,
    reproduce: String? = null,
    inputRoot: Path = root,
): BuiltMod {
    val repository = workspace.resolve("mod_source").resolve(mod.repository)
    val log = evidence.resolve("mod-${mod.repository}.log")
    val bundled = inputRoot.resolve("mods").resolve(mod.artifact)
    fun typedSourceClasses(fallback: Path, owner: String, marker: String): Path {
        val privateTree = inputRoot.parent.resolve("mod_source").resolve(owner)
        return requiredTypedClasses(if (Files.isDirectory(privateTree)) inputRoot.parent else fallback, owner, marker)
    }
    val staged = privateOutputs.resolve(mod.artifact)
    val fingerprint = productionFingerprint(repository)
    require(sourceUpdate.productionFingerprint == null || sourceUpdate.productionFingerprint == fingerprint) {
        "production inputs changed during release preparation: ${mod.repository}"
    }
    if (sourceUpdate.status in setOf("same", "restamp")) {
        require(Files.isRegularFile(bundled) && jarDeclaresMod(bundled, mod.modId)) {
            "unchanged ${mod.repository} has no valid bundled artifact to reuse"
        }
        Files.copy(bundled, staged)
        // A test-only commit may be newer than the source that produced these exact bytes.
        val commit = readSourceCommit(staged, mod) ?: error("missing source provenance for ${mod.repository}")
        if (sourceUpdate.status == "restamp") {
            annotateJar(staged, mod, commit, fingerprint, requireNotNull(ptVersion))
            return BuiltMod(mod, commit, staged, Hashes.sha256(staged), "restamped")
        }
        return BuiltMod(mod, commit, staged, Hashes.sha256(staged), "reused")
    }
    val runtime = runtimeJarBuild(repository, evidence, mod)
    Files.createDirectories(nativeLock.parent)
    // The JAR needs staging. Only an explicit force also bypasses verified class reuse.
    val init = if (inputRoot != root) root.resolve("scripts/pt-main.gradle").toString() else System.getenv("GC_PT_GRADLE_INIT")
    val buildCommand = listOf(repository.resolve("gradlew").toString()) + providerGradleFlags(
        init, System.getenv("GC_PT_OFFLINE") == "1",
        ptVersion != null || System.getenv("BC_RELEASE_FORCE_REBUILD_ALL") == "1" ||
            System.getenv("GC_PT_PROVIDER_ONLY") == "1") +
        (if (mod.repository == "better-spaceflight") {
            val tmp = evidence.resolve("spaceflight-gradle-tmp").also { Files.createDirectories(it) }
            listOf("-Dorg.gradle.jvmargs=-Xmx2G -XX:ActiveProcessorCount=2 -Djava.io.tmpdir=$tmp")
        } else emptyList()) + listOf(runtime.task) +
        if (mod.repository == "farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning" || mod.modId == "machine_parts") {
            listOf("-PkaleidoscopeJar=${requirePinnedKaleidoscopeJar()}")
        } else if (mod.repository == "thirst-was-taken-water-collection-and-purification") {
            val spiceClasses = typedSourceClasses(workspace, "farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning", SPICE_PLACED_EVENT)
            listOf("-PkaleidoscopeJar=${requirePinnedKaleidoscopeJar()}",
                "-PtypedSpiceCompileClasses=$spiceClasses",
                "-PgameplayNoticesRuntimeJar=${staging.resolve("hud-notification-library-1.0.1.jar")}")
        } else if (mod.repository == "create-heat-pipes-and-coolant-loops") {
            val waterClasses = typedSourceClasses(workspace, "thirst-was-taken-water-collection-and-purification", WATER_DRINK_EVENT)
            val spiceClasses = typedSourceClasses(workspace, "farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning", SPICE_PLACED_EVENT)
            listOf("-PtypedWaterCompileClasses=$waterClasses", "-PtypedSpiceCompileClasses=$spiceClasses")
        } else if (mod.repository == "diet-nutrition-and-metabolism") {
            val spice = staging.resolve("farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning-0.1.0.jar")
            val waterClasses = typedSourceClasses(workspace, "thirst-was-taken-water-collection-and-purification", WATER_DRINK_EVENT)
            val spiceClasses = typedSourceClasses(workspace, "farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning", SPICE_PLACED_EVENT)
            require(Files.isRegularFile(spice) && jarDeclaresMod(spice, "spices_and_seasoning")) {
                "stage the active Spice provider before physiology"
            }
            require(listOf("PlantDrinks.class", "api/BeverageEvents.class").all {
                Files.isRegularFile(waterClasses.resolve("com/goodcontent/watercollection/$it"))
            }) { "drinking-water did not produce the required nonshipping typed API classes" }
            listOf("-PspicyFarmersProviderJar=$spice", "-PtypedWaterCompileClasses=$waterClasses",
                "-PtypedSpiceCompileClasses=$spiceClasses",
                "-PgameplayNoticesRuntimeJar=${staging.resolve("hud-notification-library-1.0.1.jar")}")
        } else emptyList()
    val physiology = inputRoot.parent.resolve("mod_source/diet-nutrition-and-metabolism/build/classes/java/main")
    val typedArgs = if (inputRoot != root && Files.isDirectory(physiology) &&
        mod.modId in setOf("water_collection", "auto_fading_survival_hud", "machine_parts"))
        listOf("-PphysiologyCompileClasses=$physiology") else emptyList()
    val buildEnvironment = providerBuildEnvironment(staging) + runtime.environment + when (mod.repository) {
        // The parent already has its original -I, --no-build-cache and --rerun-tasks.
        // Machine Parts reads this environment variable for its four nested gradlew commands.
        "tinkers-construct-and-create-machine-parts-and-performance" -> System.getenv("GC_PT_MACHINE_CACHE")?.let {
            mapOf("GC_PT_COMPILE_CACHE" to it, "GC_PT_GRADLE_INIT" to root.resolve("scripts/pt-compile.gradle").toString())
        } ?: (init?.let { mapOf("GC_PT_GRADLE_INIT" to it) } ?: emptyMap())
        "lineage-world-succession-and-inheritance" -> {
            val fixture = evidence.resolve("world-axiom-compile-only").also { Files.createDirectories(it) }
            val manifest = mapper.readValue<ActiveModManifest>(root.resolve("gradle/active-custom-mods.json").toFile())
            val names = modInputs.lineageProviders.map { id -> manifest.mods.single { it.modId == id }.artifact } +
                "better-celestial-events-0.1.0.jar"
            names.forEach { name -> Files.copy(staging.resolve(name), fixture.resolve(name)) }
            val hazards = "better-chemlib-hazards-0.2.0.jar"
            require(Files.isRegularFile(staging.resolve(hazards))) {
                "World Management needs $hazards as a nonshipping API fixture; set BC_RELEASE_COMPILE_FIXTURE_DIR"
            }
            Files.copy(staging.resolve(hazards), fixture.resolve(hazards))
            val lodestone = Path.of(System.getProperty("user.home"), ".cache/bc/packwiz-downloads/mods/lodestone-1.20.1-1.6.4.1.jar")
            Files.copy(lodestone, fixture.resolve(lodestone.fileName))
            mapOf("BC_WORLD_AXIOM_COMPILE_JAR_DIR" to fixture.toString())
        }
        else -> emptyMap()
    }
    val worker = if (ptVersion != null && System.getenv("GC_PT_WORKERS") != null)
        root.resolve("scripts/pt_workers.py") else null
    runLogged(repository, lockedRuntimeCapture(nativeLock, runtime.output, staged, buildCommand + typedArgs, worker), log,
        buildEnvironment, supervisorRoot = root)
    require(Files.isRegularFile(staged) && jarDeclaresMod(staged, mod.modId)) { "${mod.artifact} does not declare ${mod.modId}" }
    val commit = localSourceIdentity(repository)
    require(commit == sourceUpdate.localCommit) { "source identity changed during build: ${mod.repository}" }
    require(productionFingerprint(repository) == fingerprint) { "production inputs changed during build: ${mod.repository}" }
    if (reproduce != null) {
        val original = reproduceRuntime(staged, bundled, mod, requireNotNull(ptVersion), reproduce)
        return BuiltMod(mod, original, staged, reproduce, "rebuilt")
    }
    val digest = stampRuntime(staged, mod, commit, fingerprint, ptVersion, null)
    return BuiltMod(mod, commit, staged, digest, "rebuilt")
}

// The fresh output must reproduce every byte, including the original source
// stamp. A newer verifier or fingerprint schema is not a new runtime version.
internal fun reproduceRuntime(staged: Path, baseline: Path, mod: ActiveMod, version: String, expected: String): String {
    require(Hashes.sha256(baseline) == expected) { "changed reproduction baseline: ${mod.repository}" }
    val metadata = requireNotNull(readSourceProperties(baseline, mod))
    val commit = requireNotNull(metadata.getProperty("commit"))
    require(metadata.getProperty("pt_version") == version)
    annotateJar(staged, mod, commit, metadata.getProperty("production_fingerprint"), version)
    require(Hashes.sha256(staged) == expected) { "${mod.repository}: fresh output differs from immutable PT $version" }
    return commit
}

internal fun stampRuntime(staged: Path, mod: ActiveMod, commit: String, fingerprint: String,
                          version: String?, baseline: Path?): String {
    if (baseline != null) {
        val previous = requireNotNull(readSourceProperties(baseline, mod)?.getProperty("pt_version"))
        require(version != null && version != previous)
        // Compare with the previous label first: a tentative version bump must
        // not itself make a freshly compiled identical output look different.
        annotateJar(staged, mod, commit, fingerprint, previous)
        val digest = Hashes.sha256(staged)
        if (digest == Hashes.sha256(baseline)) return digest
    }
    annotateJar(staged, mod, commit, fingerprint, version)
    return Hashes.sha256(staged)
}

internal fun sourceUpdateStatus(localCommit: String, bundledCommit: String?): String = when {
    bundledCommit == null -> "baseline-missing"
    localCommit == bundledCommit -> "same"
    else -> "changed"
}

// Exported source trees have no Git revision. Keep that distinction explicit in provenance;
// never manufacture a commit or silently substitute bundled bytes for local production inputs.
internal fun localSourceIdentity(repository: Path): String {
    require(repository.resolve(".git").exists() || (Files.isDirectory(repository.resolve("src/main")) &&
        listOf("build.gradle", "build.gradle.kts").any { Files.isRegularFile(repository.resolve(it)) })) {
        "missing or incomplete source repository: $repository"
    }
    if (repository.resolve(".git").exists()) {
        val branch = capture(repository, listOf("git", "--no-optional-locks", "status", "--porcelain=v2", "--branch", "-uno"))
        if ("# branch.oid (initial)" !in branch.lines()) {
            return capture(repository, listOf("git", "rev-parse", "HEAD")).trim()
        }
        // A newly initialized repository has no commit yet. Bind the actual production inputs.
        require(Files.isDirectory(repository.resolve("src/main")) &&
            listOf("build.gradle", "build.gradle.kts").any { Files.isRegularFile(repository.resolve(it)) }) {
            "incomplete uncommitted source repository: $repository"
        }
    }
    return "source-snapshot-sha256:${productionFingerprint(repository)}"
}

internal fun inspectSourceUpdate(root: Path, workspace: Path, mod: ActiveMod): SourceUpdate {
    val repository = workspace.resolve("mod_source").resolve(mod.repository)
    val localCommit = localSourceIdentity(repository)
    val bundled = root.resolve("mods").resolve(mod.artifact)
    val bundledCommit = readSourceCommit(bundled, mod)
    val fingerprint = productionFingerprint(repository)
    val bundledFingerprint = readSourceProperties(bundled, mod)?.getProperty("production_fingerprint")
    val status = when {
        bundledCommit == null -> "baseline-missing"
        bundledFingerprint != null -> if (bundledFingerprint == fingerprint) "same" else "changed"
        !localCommit.startsWith("source-snapshot-sha256:") &&
            bundledCommit == localCommit && productionInputsUnchangedSinceHead(repository) -> "same"
        else -> "changed"
    }
    return SourceUpdate(mod.repository, mod.artifact, localCommit, bundledCommit, status, fingerprint)
}

internal fun readSourceCommit(path: Path, mod: ActiveMod): String? =
    readSourceProperties(path, mod)?.getProperty("commit")?.takeIf { it.isNotBlank() }

private fun readSourceProperties(path: Path, mod: ActiveMod): java.util.Properties? = runCatching {
    if (!Files.isRegularFile(path)) return@runCatching null
    JarFile(path.toFile()).use { jar ->
        val entry = jar.getJarEntry(SOURCE_METADATA_ENTRY) ?: return@use null
        val properties = java.util.Properties()
        jar.getInputStream(entry).use(properties::load)
        properties.takeIf { it.getProperty("schema") == SOURCE_METADATA_SCHEMA &&
            it.getProperty("repository") == mod.repository && it.getProperty("mod_id") == mod.modId }
    }
}.getOrNull()

// PT identity belongs exclusively in source metadata. Never edit the Forge descriptor.
internal fun validateModName(toml: String, modId: String) {
    val headers = Regex("""(?m)^[ \t]*\[""").findAll(toml).map { it.range.first }.toList() + toml.length
    val section = headers.zipWithNext().singleOrNull { (start, end) ->
        val text = toml.substring(start, end)
        text.substringBefore('\n').trim() == "[[mods]]" &&
            Regex("""(?m)^[ \t]*modId\s*=\s*"${Regex.escape(modId)}"[ \t]*\r?$""").containsMatchIn(text)
    } ?: error("$modId: missing or ambiguous primary Forge declaration")
    val label = Regex("""(?m)^[ \t]*displayName[ \t]*=[ \t]*"([^"\r\n]+)"[ \t]*\r?$""")
        .findAll(toml.substring(section.first, section.second)).singleOrNull()?.groups?.get(1)
        ?: error("$modId: missing or ambiguous displayName")
    check(label.value.isNotBlank() && !Regex("""\d+\.\d+""").containsMatchIn(label.value)) {
        "$modId: expected a version-free Forge displayName"
    }
}

internal fun annotateJar(path: Path, mod: ActiveMod, commit: String, fingerprint: String? = null, ptVersion: String? = null) {
    val temporary = path.resolveSibling(".${path.fileName}.source-metadata.tmp")
    val metadata = """
        schema=$SOURCE_METADATA_SCHEMA
        repository=${mod.repository}
        mod_id=${mod.modId}
        commit=$commit
    """.trimIndent() + "\n" + (fingerprint?.let { "production_fingerprint=$it\n" } ?: "") +
        (ptVersion?.let { "pt_version=$it\npt_display=PT $it\n" } ?: "")
    // Use a fixed DOS-local time, not a timezone-dependent epoch or Gradle's build time.
    fun stableEntry(name: String) = JarEntry(name).apply {
        setTimeLocal(java.time.LocalDateTime.of(2000, 1, 1, 0, 0))
    }
    JarFile(path.toFile()).use { source ->
        if (ptVersion != null) {
            require(ptVersion.matches(Regex("[0-9]+\\.[0-9]+\\.[0-9]+")))
            val entry = source.getJarEntry("META-INF/mods.toml") ?: error("missing Forge descriptor: $path")
            val toml = source.getInputStream(entry).bufferedReader(Charsets.UTF_8).use { it.readText() }
            validateModName(toml, mod.modId)
        }
        JarOutputStream(Files.newOutputStream(temporary)).use { output ->
            source.entries().asSequence()
                .filter { it.name != SOURCE_METADATA_ENTRY }
                .sortedWith(compareBy({ it.name != JarFile.MANIFEST_NAME }, { it.name }))
                .forEach { entry ->
                    // Keep STORED members uncompressed, including nested libraries.
                    val copy = stableEntry(entry.name)
                    if (entry.method == java.util.zip.ZipEntry.STORED) {
                        copy.method = entry.method
                        copy.size = entry.size
                        copy.crc = entry.crc
                    }
                    output.putNextEntry(copy)
                    source.getInputStream(entry).use { it.copyTo(output) }
                    output.closeEntry()
                }
            output.putNextEntry(stableEntry(SOURCE_METADATA_ENTRY))
            output.write(metadata.toByteArray(Charsets.UTF_8))
            output.closeEntry()
        }
    }
    Files.move(temporary, path, StandardCopyOption.REPLACE_EXISTING)
}

internal fun jarDeclaresMod(path: Path, modId: String): Boolean = runCatching {
    JarFile(path.toFile()).use { jar ->
        val entry = jar.getJarEntry("META-INF/mods.toml") ?: return@use false
        jar.getInputStream(entry).bufferedReader().use { reader ->
            var inModDeclaration = false
            reader.lineSequence().any { line ->
                val trimmed = line.trim()
                if (trimmed.startsWith("[[") && trimmed.endsWith("]]")) {
                    inModDeclaration = trimmed == "[[mods]]"
                    false
                } else {
                    inModDeclaration && Regex("""modId\s*=\s*[\"']${Regex.escape(modId)}[\"']""").matches(trimmed)
                }
            }
        }
    }
}.getOrDefault(false)

// Conservative production boundary: unknown build inputs count; documentation and test-only
// trees do not. Untracked, non-ignored production files participate just like tracked files.
internal fun isProductionInput(path: String): Boolean {
    val parts = path.split('/')
    val testTrees = modInputs.testTrees
    // Runtime resources can themselves be Markdown or reside in a package named tests.
    if (parts.first() == "src") return parts.getOrNull(1) !in testTrees
    if (parts.first() in setOf("build", ".gradle", ".git", "generated", "logs", "run", "runs", "native-evidence")) return false
    if (path.startsWith(".github/workflows/")) return false
    return !((parts.size == 1 || parts.first() == "docs") && path.endsWith(".md", ignoreCase = true)) &&
        path !in modInputs.metadata
}

internal fun productionFingerprint(repository: Path): String = fingerprintInputs(repository, { path ->
    val name = repository.fileName.toString()
    path in modInputs.productionOnly[name].orEmpty() ||
        (isProductionInput(path) && path !in modInputs.verificationOnly[name].orEmpty())
})

internal fun sourceVerificationFingerprint(repository: Path): String = fingerprintInputs(repository, { path ->
    isProductionInput(path) || path.startsWith("src/") || path.substringBefore('/') in modInputs.testTrees ||
        path in setOf("AGENTS.md", ".gitignore", ".gitattributes")
}, includeIgnoredSourceInputs = true)

private fun fingerprintInputs(repository: Path, included: (String) -> Boolean, includeIgnoredSourceInputs: Boolean = false): String {
    val digest = java.security.MessageDigest.getInstance("SHA-256")
    val listed = if (!repository.resolve(".git").exists()) {
        val files = mutableListOf<String>()
        Files.walkFileTree(repository, object : java.nio.file.SimpleFileVisitor<Path>() {
            override fun preVisitDirectory(dir: Path, attrs: java.nio.file.attribute.BasicFileAttributes): java.nio.file.FileVisitResult =
                if (dir == repository || included(repository.relativize(dir).toString() + "/"))
                    java.nio.file.FileVisitResult.CONTINUE else java.nio.file.FileVisitResult.SKIP_SUBTREE
            override fun visitFile(file: Path, attrs: java.nio.file.attribute.BasicFileAttributes): java.nio.file.FileVisitResult {
                files += repository.relativize(file).toString()
                return java.nio.file.FileVisitResult.CONTINUE
            }
        })
        files.joinToString("\u0000")
    } else capture(repository, listOf("git", "ls-files", "-z", "--cached", "--others", "--exclude-standard")) +
        if (includeIgnoredSourceInputs) capture(repository, listOf("git", "ls-files", "-z", "--others", "--ignored", "--exclude-standard", "--",
            "src", "test", "tests", "gametest", "gameTest", "testFixtures", "AGENTS.md", "gradle", "gradlew", "gradlew.bat",
            "build.gradle", "build.gradle.kts", "settings.gradle", "settings.gradle.kts", "gradle.properties", "scripts")) else ""
    val paths = listed.split('\u0000').filter { it.isNotEmpty() && included(it) }.distinct().sorted()
    paths.forEach { relative ->
        digest.update(relative.toByteArray(Charsets.UTF_8))
        digest.update(0.toByte())
        val file = repository.resolve(relative)
        digest.update(if (Files.isExecutable(file)) 1.toByte() else 0.toByte())
        if (Files.isSymbolicLink(file)) digest.update(Files.readSymbolicLink(file).toString().toByteArray(Charsets.UTF_8))
        if (Files.isRegularFile(file)) {
            digest.update(1.toByte())
            Files.newInputStream(file).use { input ->
                val buffer = ByteArray(65536)
                while (true) {
                    val count = input.read(buffer)
                    if (count < 0) break
                    digest.update(buffer, 0, count)
                }
            }
        } else digest.update(2.toByte()) // A tracked deletion is itself an input change.
        digest.update(0.toByte())
    }
    return digest.digest().joinToString("") { "%02x".format(it) }
}

internal fun productionInputsUnchangedSinceHead(repository: Path): Boolean {
    val changed = capture(repository, listOf("git", "diff", "--name-only", "--no-renames", "-z", "HEAD", "--")) +
        capture(repository, listOf("git", "ls-files", "-z", "--others", "--exclude-standard"))
    return changed.split('\u0000').none { it.isNotEmpty() && isProductionInput(it) }
}

internal fun requireStableCandidates(candidates: CandidatePair) {
    require(Hashes.sha256(candidates.client) == candidates.clientSha256 &&
        Hashes.sha256(candidates.server) == candidates.serverSha256) { "release candidate hashes changed" }
}

internal fun requireAmbientAttributionEnabled(serverLog: Path) {
    require(Files.isRegularFile(serverLog) && Files.newBufferedReader(serverLog).use { reader ->
        reader.lineSequence().none { it.contains("Ambient rate attribution disabled:") }
    }) { "ambient temperature rate attribution disabled or raw server log missing: $serverLog" }
}

internal fun validateSmokeEvidence(path: Path, runId: String, candidates: CandidatePair, started: Instant, tier: String = "smoke"): ValidatedRuntimeReceipt {
    require(tier == "smoke") { "unknown runtime tier" }
    require(Files.isRegularFile(path)) { "missing successful $tier evidence: $path" }
    require(!Files.getLastModifiedTime(path).toInstant().isBefore(started.truncatedTo(java.time.temporal.ChronoUnit.SECONDS))) {
        "stale $tier evidence: $path"
    }
    val bytes = Files.readAllBytes(path)
    val result = mapper.readTree(bytes)
    require(result.path("run_id").asText() == runId && result.path("tier").asText() == tier &&
        result.path("status").asText() == "passed") { "$tier evidence is not a successful result for release $runId" }
    val pair = result.path("candidates")
    fun matches(name: String, expected: Path): Boolean = runCatching {
        Path.of(pair.path(name).asText()).toAbsolutePath().normalize() == expected.toAbsolutePath().normalize()
    }.getOrDefault(false)
    require(matches("client", candidates.client) && matches("server", candidates.server) &&
        pair.path("client_sha256").asText() == candidates.clientSha256 &&
        pair.path("server_sha256").asText() == candidates.serverSha256) { "$tier evidence does not match the exact release pair" }
    requireStableCandidates(candidates)
    // A production EMI recipe-screen injector can fail at WARN level while Smoke
    // still joins. Its absence disables available-first crafting guidance, so
    // reject that exact regression using the retained real client log.
    val clientLog = path.parent.resolve("client.log")
    require(Files.isRegularFile(clientLog) && Files.newBufferedReader(clientLog).use { reader ->
        reader.lineSequence().none { it.contains("Mixin apply failed cross_mod_fixes.mixins.json:emi.RecipeScreenMixin") }
    }) { "client EMI recipe-screen mixin failed or its raw Smoke log is missing: $clientLog" }
    // A KubeJS recipe with an absent result can fail at server reload without
    // stopping Smoke. Reject the actual malformed-output signature in the retained
    // raw server log rather than treating a successful login as recipe validity.
    val serverLog = path.parent.resolve("server.log")
    require(Files.isRegularFile(serverLog) && Files.newBufferedReader(serverLog).use { reader ->
        reader.lineSequence().none { line ->
            line.contains("Failed to create recipe for type") &&
                line.contains("ItemStack 'result' can't be empty!")
        }
    }) { "KubeJS recipe has an empty result or its raw Smoke server log is missing: $serverLog" }
    // Cold Sweat's ambient-only rate seam fails closed when its pinned WORLD
    // modifier order changes. A passing login must not certify that disabled path.
    requireAmbientAttributionEnabled(serverLog)
    val summary = Regex("""Loaded (\d+)/(\d+) KubeJS startup scripts in [\d.]+ s with (\d+) errors? and \d+ warnings?\b""")
    for (log in listOf(clientLog, serverLog)) {
        var seen = false
        Files.newBufferedReader(log).useLines { lines -> lines.forEach { line ->
            require(log != serverLog || "Error in 'ServerEvents.recipes'" !in line) {
                "KubeJS recipe callback failed in $log: $line"
            }
            summary.find(line)?.destructured?.let { (loaded, total, errors) ->
                require(loaded == total && total != "0" && errors == "0") { "Failed KubeJS startup in $log: $line" }
                seen = true
            }
        } }
        require(seen) { "Missing KubeJS startup summary in $log" }
    }
    return ValidatedRuntimeReceipt.fromValidatedBytes(path, bytes)
}

internal fun requireReleaseRunId(runId: String) {
    require(runId.matches(Regex("[A-Za-z0-9][A-Za-z0-9_.-]{0,127}"))) {
        "Release run ID must be a single path component (1–128 letters, digits, dots, underscores or hyphens, starting with a letter or digit)"
    }
}

internal fun withReleaseDependencyWarmup(root: Path, runId: String, resolve: (Path) -> Unit) {
    requireReleaseRunId(runId)
    val build = root.resolve("build").createDirectories()
    require(Files.isDirectory(build, NOFOLLOW_LINKS)) { "Unsafe release build directory: $build" }
    val parent = build.resolve("release-dependency-warmup").createDirectories()
    require(Files.isDirectory(parent, NOFOLLOW_LINKS)) { "Unsafe dependency warmup directory: $parent" }
    // Creation succeeds only for a new directory; a failed acquisition must
    // never enter the cleanup path for another run's existing files.
    val dir = Files.createDirectory(parent.resolve(runId))
    val stamp = Files.readAttributes(dir, BasicFileAttributes::class.java, NOFOLLOW_LINKS)
    val owned = requireNotNull(stamp.fileKey()) { "Cannot establish ownership of warmup directory: $dir" }
    val originalPath = dir.toRealPath()
    var failure: Throwable? = null
    try {
        resolve(dir)
    } catch (error: Throwable) {
        failure = error
        throw error
    } finally {
        try {
            val current = Files.readAttributes(dir, BasicFileAttributes::class.java, NOFOLLOW_LINKS)
            require(current.isDirectory && current.fileKey() == owned && dir.toRealPath() == originalPath) {
                "Dependency warmup directory was replaced; refusing cleanup: $dir"
            }
            Files.walk(dir).use { paths -> paths.sorted(Comparator.reverseOrder()).forEach { Files.delete(it) } }
        } catch (cleanup: Exception) {
            if (failure == null) throw cleanup
            failure.addSuppressed(cleanup)
        }
    }
}

internal fun packageResolveCommand(root: Path, target: Path): List<String> = listOf(
    root.resolve("package.sh").toString(),
    "resolve",
    root.toString(),
    target.toString(),
    "client",
)

// Retirement is applied only during a separately authorized release, after
// staging and (on the strict path) the workspace preservation gate. Never
// mutate the installed JAR or index while authoring this next-release plan.
internal fun retireCookingForNextRelease(root: Path, evidence: Path) {
    val mods = root.resolve("mods")
    val old = mods.resolve(RETIRED_COOKING_ARTIFACT)
    if (Files.exists(old, java.nio.file.LinkOption.NOFOLLOW_LINKS)) {
        require(Files.isRegularFile(old) && !Files.isSymbolicLink(old) && jarDeclaresMod(old, "better_cooking")) {
            "retired Cooking path is not the expected installed custom JAR"
        }
        val backup = evidence.resolve("retired-cooking-installed.jar")
        Files.copy(old, backup)
        require(Hashes.sha256(old) == Hashes.sha256(backup)) { "retired Cooking backup changed" }
        Files.delete(old)
    }
    Files.list(mods).use { files ->
        require(files.filter { Files.isRegularFile(it) && it.name.endsWith(".jar") }
            .noneMatch { jarDeclaresMod(it, "better_cooking") }) {
            "another Cooking JAR remains in the candidate runtime directory"
        }
    }
}

internal fun requireRetiredCookingAbsent(pair: CandidatePair) {
    listOf(pair.client, pair.server).forEach { archive ->
        java.util.zip.ZipFile(archive.toFile()).use { zip ->
            require(zip.entries().asSequence().none { it.name.endsWith("/mods/$RETIRED_COOKING_ARTIFACT") ||
                it.name == "mods/$RETIRED_COOKING_ARTIFACT" }) {
                "retired Cooking JAR was copied into the candidate: $archive"
            }
        }
    }
}

// Compile-only fixtures are explicit inputs, never added to the active runtime deployment list.
// Bundled providers seed compile inputs except the retired Cooking JAR;
// ordered active builds replace their own JARs.
internal fun seedProviderStaging(bundled: Path, staging: Path, compileFixtures: Path? = null): List<Path> {
    staging.createDirectories()
    fun copyDirectory(directory: Path, optional: Boolean) {
        require(Files.isDirectory(directory)) { "missing provider directory: $directory" }
        Files.list(directory).use { paths ->
            paths.filter { Files.isRegularFile(it) && it.name.endsWith(".jar") && it.name != RETIRED_COOKING_ARTIFACT }
                .sorted().forEach { source ->
                val target = staging.resolve(source.fileName)
                require(!optional || !target.exists() || Hashes.sha256(source) == Hashes.sha256(target)) {
                    "compile-only fixture must not override bundled provider: ${source.name}"
                }
                Files.copy(source, target, StandardCopyOption.REPLACE_EXISTING)
            }
        }
    }
    copyDirectory(bundled, false)
    compileFixtures?.let { copyDirectory(it, true) }
    return Files.list(staging).use { paths -> paths.filter { it.name.endsWith(".jar") }.sorted().toList() }
}

internal fun providerBuildEnvironment(staging: Path): Map<String, String> =
    mapOf("BC_CUSTOM_MOD_JAR_DIR" to staging.toAbsolutePath().normalize().toString())

internal class ReleaseWorkerWave(private val executor: ExecutorService) {
    private val submitted = mutableListOf<Future<*>>()
    fun <T> submit(work: () -> T): Future<T> = executor.submit(Callable(work)).also { submitted.add(it) }
    fun cancel() { submitted.forEach { it.cancel(true) }; executor.shutdownNow() }
}

internal fun <T> withReleaseWorkers(executor: ExecutorService, execute: (ReleaseWorkerWave) -> T): T {
    val wave = ReleaseWorkerWave(executor)
    var primary: Throwable? = null
    try {
        return execute(wave)
    } catch (error: Throwable) {
        primary = error
        throw error
    } finally {
        if (primary == null) executor.shutdown() else wave.cancel()
        var interrupted: InterruptedException? = primary as? InterruptedException
        while (!executor.isTerminated) {
            try { executor.awaitTermination(1, TimeUnit.SECONDS) }
            catch (error: InterruptedException) {
                if (interrupted == null) interrupted = error
                wave.cancel()
            }
        }
        if (interrupted != null) {
            Thread.currentThread().interrupt()
            if (primary == null) throw interrupted
            if (primary !== interrupted) primary.addSuppressed(interrupted)
        }
    }
}

internal fun publishProviderWave(staging: Path, privateOutputs: Path, built: List<BuiltMod>): List<BuiltMod> {
    require(built.map { it.definition.artifact }.toSet().size == built.size) { "duplicate provider outputs in wave" }
    // No worker reads or writes staging after the wave closes and before all
    // of its independently verified outputs move into the next input view.
    built.forEach { artifact ->
        require(artifact.jar == privateOutputs.resolve(artifact.definition.artifact) && artifact.jar.parent == privateOutputs &&
            Files.isRegularFile(artifact.jar, NOFOLLOW_LINKS) && Hashes.sha256(artifact.jar) == artifact.sha256) {
            "invalid or changed private provider output: ${artifact.definition.repository}"
        }
    }
    return built.map { artifact ->
        val destination = staging.resolve(artifact.definition.artifact)
        Files.move(artifact.jar, destination, StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
        artifact.copy(jar = destination)
    }
}

internal fun lockedRuntimeCapture(lock: Path, raw: Path, output: Path, command: List<String>, worker: Path? = null): List<String> {
    require(command.isNotEmpty())
    // Keep the private worker lease or serial lock through the copy, before another build can
    // replace build/libs. Annotation happens only on the private copy.
    val capture = "input=\"\$1\"; output=\"\$2\"; shift 2; \"\$@\" && cp -- \"\$input\" \"\$output\""
    val owner = if (worker == null) listOf("flock", "--wait", "1800", lock.toString())
        else listOf("python3", "-B", worker.toString())
    return owner + listOf("bash", "-c", capture, "capture-release-runtime",
        raw.toString(), output.toString()) + command
}

internal fun waitForLoggedWorkload(process: Process): Int {
    try { return process.waitFor() }
    catch (error: InterruptedException) {
        try {
            if (process.isAlive) process.destroy()
            while (process.isAlive) {
                try { process.waitFor(1, TimeUnit.SECONDS) }
                catch (interrupted: InterruptedException) { error.addSuppressed(interrupted) }
            }
        } finally {
            Thread.currentThread().interrupt()
        }
        throw error
    }
}

private fun runLogged(cwd: Path, command: List<String>, log: Path, environment: Map<String, String> = emptyMap(),
                      supervisorRoot: Path = cwd) {
    val supervisor = supervisorRoot.resolve("scripts/pack_test_children.py").toAbsolutePath().normalize()
    require(Files.isRegularFile(supervisor, NOFOLLOW_LINKS)) { "release workload supervisor is missing: $supervisor" }
    log.parent.createDirectories()
    val managed = listOf("python3", "-B", supervisor.toString()) + command
    val process = ProcessBuilder(managed).directory(cwd.toFile()).redirectErrorStream(true).redirectOutput(log.toFile())
        .apply { environment().putAll(environment) }.start()
    val status = waitForLoggedWorkload(process)
    require(status == 0) { "command failed ($status): ${command.joinToString(" ")}; see $log" }
}

// Fresh-source releases are deliberately a separate opt-in contract. Legacy receipts and
// accepted distributions are never upgraded or reinterpreted by this path.
@com.fasterxml.jackson.databind.annotation.JsonNaming(com.fasterxml.jackson.databind.PropertyNamingStrategies.SnakeCaseStrategy::class)
data class FreshInputSnapshot(val path: String, val sha256: String, val kind: String = "file")

@com.fasterxml.jackson.databind.annotation.JsonNaming(com.fasterxml.jackson.databind.PropertyNamingStrategies.SnakeCaseStrategy::class)
data class QualifiedFreshSource(
    val repository: String,
    val head: String,
    val productionFingerprint: String,
    val sourceVerificationFingerprint: String,
    val rawSha256: String,
    val qualification: FreshInputSnapshot,
    val providerSha256: Map<String, String> = emptyMap(),
    val externalInputs: List<FreshInputSnapshot> = emptyList(),
    val gradleProperties: Map<String, String> = emptyMap(),
)

@com.fasterxml.jackson.databind.annotation.JsonNaming(com.fasterxml.jackson.databind.PropertyNamingStrategies.SnakeCaseStrategy::class)
data class FreshSourcePlan(
    val schema: String,
    val sources: List<QualifiedFreshSource>,
    val thirdPartyPins: Map<String, String>,
    val qualificationNotBeforeUtc: String,
    val createdUtc: String,
    val worldManagementSupervisor: FreshInputSnapshot? = null,
)

internal class FreshReleaseBlocked(message: String) : IllegalStateException(message)
private const val GAMEPLAY_NOTICES_PROPERTY = "gameplayNoticesRuntimeJar"
private const val GAMEPLAY_NOTICES_ARTIFACT = "hud-notification-library-1.0.1.jar"
private val HUD_RUNTIME_CONSUMERS = setOf("thirst-was-taken-water-collection-and-purification", "diet-nutrition-and-metabolism")
private const val FROZEN_WLM_REPOSITORY = "lineage-world-succession-and-inheritance"
private const val FROZEN_WLM_ARTIFACT = "lineage-world-succession-and-inheritance-0.1.0.jar"
private const val FROZEN_WLM_SHA256 = "a212e5145e138f3108442796bf5a5a73e0666d9590da20c1822e532ed5fc5a8d"
private const val FROZEN_SUPERVISOR_SHA256 = "693e9073c91f935c96b58146c515a18baf798204da76d6bc849197c4778fc381"
private const val ACCEPTED_BUILD1_SERVER_SHA256 = "90118aea757e7ee2478d43220523ac5443dbaf3a7bdcdc3106d9d6dfa1466bdf"
private val frozenLaunchers = mapOf(
    "run.sh" to "149f4b4af44cd9b3001174346a8788561c205a61014ada6df780ceb6b6e27c7b",
    "run-forge.sh" to "848479c8d43aae0a94beac540727b763826620a2920d4ac7f6738732feaaf78c",
)

/** Stable provenance reference for the user's standing full-pack EULA/world approval.
 * Approval is recorded in AGENTS.md; no per-run environment token or plan claim is required. */
internal fun requireFreshRuntimeAuthorization(@Suppress("UNUSED_PARAMETER") environment: Map<String, String>): String =
    "standing-full-pack-approval-2026-10-27"

internal fun validateFreshQualificationCohort(plan: FreshSourcePlan, environment: Map<String, String>): Pair<Instant, Instant> {
    val request = environment["BC_FRESH_SOURCE_REQUEST_NOT_BEFORE_UTC"]?.takeIf { it.isNotBlank() }
        ?: throw FreshReleaseBlocked("fresh release blocked: externally recorded current-request lower bound is absent")
    require(request.endsWith("Z") && plan.qualificationNotBeforeUtc.endsWith("Z") && plan.createdUtc.endsWith("Z")) { "fresh cohort boundaries must be ISO UTC instants" }
    val floor = Instant.parse(request)
    val start = Instant.parse(plan.qualificationNotBeforeUtc)
    val created = Instant.parse(plan.createdUtc)
    require(!start.isBefore(floor) && !created.isBefore(start) && !created.isAfter(Instant.now())) {
        "fresh qualification cohort predates the independently recorded request or has invalid chronology"
    }
    return start to created
}

internal fun requireTypedProviderOrder(mods: List<ActiveMod>) {
    val byRepository = mods.associateBy { it.repository }
    val water = byRepository["thirst-was-taken-water-collection-and-purification"]
    val heat = byRepository["create-heat-pipes-and-coolant-loops"]
    require(water != null && heat != null &&
        "farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning" in water.dependsOn &&
        heat.dependsOn.containsAll(listOf("thirst-was-taken-water-collection-and-purification", "farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning"))) {
        "typed source build order must be Spice -> Water -> Heat"
    }
}

internal fun freshDependencyOrder(mods: List<ActiveMod>): List<ActiveMod> {
    require(mods.map { it.repository }.toSet().size == mods.size) { "duplicate source repository" }
    val pending = mods.associateBy { it.repository }.toMutableMap()
    val ordered = mutableListOf<ActiveMod>()
    while (pending.isNotEmpty()) {
        val ready = pending.values.filter { mod -> mod.dependsOn.all { dependency -> ordered.any { it.repository == dependency } } }
        require(ready.isNotEmpty()) { "missing provider or cyclic fresh source dependency: ${pending.keys}" }
        ready.forEach { ordered += it; pending.remove(it.repository) }
    }
    return ordered
}

internal fun validateFreshSourcePopulation(manifest: ActiveModManifest, plan: FreshSourcePlan) {
    require(manifest.schema == "bc.active_custom_mods.v1" && plan.schema == "bc.fresh_custom_sources.v1") { "unsupported fresh-source manifest/plan schema" }
    require(manifest.mods.isNotEmpty() && manifest.mods.map { it.repository }.toSet().size == manifest.mods.size &&
        manifest.mods.map { it.modId }.toSet().size == manifest.mods.size &&
        manifest.mods.map { it.artifact }.toSet().size == manifest.mods.size) {
        "fresh source release requires distinct approved active repository/mod/artifact identities"
    }
    require(manifest.mods.any { it.repository == "farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning" }) { "Spicy Farmers must be explicitly active" }
    require(manifest.mods.none { it.repository == "better-finite-water" }) {
        "incomplete Finite Water is not an authorized runtime input"
    }
    require(manifest.mods.count { it.repository == FROZEN_WLM_REPOSITORY } == 1) {
        "new World Management must be active in the fresh-source cohort"
    }
    require(manifest.mods.none { it.repository == "better-cooking" || it.modId == "better_cooking" }) {
        "retired Cooking must not enter the next fresh-source cohort"
    }
    require(plan.sources.size == manifest.mods.size && plan.sources.map { it.repository }.toSet() ==
        manifest.mods.map { it.repository }.toSet()) {
        "every approved active source, including World Management, must be freshly qualified and built"
    }
    val physiology = manifest.mods.single { it.repository == "diet-nutrition-and-metabolism" }
    require(physiology.dependsOn.containsAll(listOf("thirst-was-taken-water-collection-and-purification", "farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning"))) {
        "Physiology must follow its typed Water and Spice providers"
    }
    requireTypedProviderOrder(manifest.mods)
    freshDependencyOrder(manifest.mods)
}

internal fun validateFreshSourceBindings(manifest: ActiveModManifest, plan: FreshSourcePlan,
    workspace: Path = Path.of(System.getProperty("user.home"))) {
    val definitions = manifest.mods.associateBy { it.repository }
    val sources = plan.sources.associateBy { it.repository }
    plan.sources.forEach { source ->
        val definition = definitions.getValue(source.repository)
        val required = definition.dependsOn.associate { dependency ->
            definitions.getValue(dependency).artifact to sources.getValue(dependency).rawSha256
        }
        require(source.providerSha256 == required) { "qualified provider bindings must exactly match the resolved fresh-source DAG: ${source.repository}" }
        freshGradleProperties(source, Path.of("qualified-staging")) // Validate all properties before creating actual staging.
    }
    val physiology = sources.getValue("diet-nutrition-and-metabolism")
    val spice = definitions.getValue("farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning").artifact
    val water = definitions.getValue("thirst-was-taken-water-collection-and-purification").artifact
    require(physiology.gradleProperties["spicyFarmersProviderJar"] == "@staging/$spice" &&
        (physiology.gradleProperties["drinkingWaterRuntimeJar"] == null || physiology.gradleProperties["drinkingWaterRuntimeJar"] == "@staging/$water")) {
        "Physiology must bind newly qualified staged Water/Spice; no legacy or compile-only Spice substitute"
    }
    val spiceSource = sources.getValue("farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning")
    val waterSource = sources.getValue("thirst-was-taken-water-collection-and-purification")
    val heatSource = sources.getValue("create-heat-pipes-and-coolant-loops")
    val spiceClasses = workspace.resolve("mod_source/farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning/build/classes/java/main").toAbsolutePath().normalize()
    val waterClasses = workspace.resolve("mod_source/thirst-was-taken-water-collection-and-purification/build/classes/java/main").toAbsolutePath().normalize()
    fun boundInput(source: QualifiedFreshSource, key: String, expected: Path, kind: String, marker: String? = null) {
        val path = expected.toAbsolutePath().normalize()
        require(source.gradleProperties[key] == path.toString()) {
            "${source.repository} must bind qualified $key from its exact provider source"
        }
        val input = source.externalInputs.singleOrNull {
            it.kind == kind && Path.of(it.path).toAbsolutePath().normalize() == path
        }
        require(input != null && Regex("[0-9a-f]{64}").matches(input.sha256) &&
            (kind != "file" || (input.sha256 == PINNED_KC_SHA256 && !Files.isSymbolicLink(path))) &&
            (marker == null || Files.isRegularFile(path.resolve(marker)))) {
            "${source.repository} lacks hash-pinned $key provider input"
        }
        requireSnapshot(input)
    }
    val kc = pinnedKaleidoscopeJar()
    boundInput(spiceSource, "kaleidoscopeJar", kc, "file")
    boundInput(waterSource, "kaleidoscopeJar", kc, "file")
    boundInput(waterSource, "typedSpiceCompileClasses", spiceClasses, "tree", SPICE_PLACED_EVENT)
    boundInput(heatSource, "typedWaterCompileClasses", waterClasses, "tree", WATER_DRINK_EVENT)
    boundInput(heatSource, "typedSpiceCompileClasses", spiceClasses, "tree", SPICE_PLACED_EVENT)
    boundInput(physiology, "typedWaterCompileClasses", waterClasses, "tree", WATER_DRINK_EVENT)
    boundInput(physiology, "typedSpiceCompileClasses", spiceClasses, "tree", SPICE_PLACED_EVENT)
}

internal fun inputSnapshotHash(path: Path, kind: String): String {
    if (kind == "file") return Hashes.sha256(path)
    require(kind == "tree" && Files.isDirectory(path)) { "unsupported or missing external input: $path ($kind)" }
    val digest = java.security.MessageDigest.getInstance("SHA-256")
    Files.walk(path).use { paths -> paths.sorted().forEach { file ->
        require(!Files.isSymbolicLink(file)) { "external class snapshots cannot contain symlinks: $file" }
        if (Files.isDirectory(file)) return@forEach
        require(Files.isRegularFile(file)) { "external class snapshots must contain regular files: $file" }
        digest.update(path.relativize(file).toString().replace('\\', '/').toByteArray(Charsets.UTF_8))
        digest.update(0.toByte()); digest.update(Hashes.sha256(file).toByteArray(Charsets.US_ASCII)); digest.update(0.toByte())
    } }
    return digest.digest().joinToString("") { "%02x".format(it) }
}

private fun requireSnapshot(snapshot: FreshInputSnapshot) {
    require(Regex("[0-9a-f]{64}").matches(snapshot.sha256) &&
        inputSnapshotHash(Path.of(snapshot.path), snapshot.kind) == snapshot.sha256) { "qualified input changed: ${snapshot.path}" }
}

internal fun validateQualifiedFreshSource(
    repository: Path, mod: ActiveMod, source: QualifiedFreshSource,
    qualificationNotBefore: Instant? = null, planCreated: Instant? = null,
) {
    require(source.repository == mod.repository && source.head.isNotBlank() &&
        Regex("[0-9a-f]{64}").matches(source.productionFingerprint) && Regex("[0-9a-f]{64}").matches(source.sourceVerificationFingerprint) &&
        Regex("[0-9a-f]{64}").matches(source.rawSha256)) {
        "missing qualified source identity: ${mod.repository}"
    }
    require(capture(repository, listOf("git", "rev-parse", "HEAD")).trim() == source.head &&
        productionFingerprint(repository) == source.productionFingerprint && sourceVerificationFingerprint(repository) == source.sourceVerificationFingerprint) {
        "qualified production/verification snapshot changed: ${mod.repository}"
    }
    requireSnapshot(source.qualification)
    require(source.qualification.kind == "file") { "qualification receipt must be a file" }
    val receipt = mapper.readTree(Path.of(source.qualification.path).toFile())
    if (receipt.path("status").asText() == "blocked" || receipt.path("native_status").asText() == "blocked") {
        throw FreshReleaseBlocked("source verification blocked: ${mod.repository}; see ${source.qualification.path}")
    }
    require(receipt.path("schema").asText() == "bc.source_qualification.v1" &&
        receipt.path("status").asText() == "passed" && receipt.path("repository").asText() == mod.repository &&
        receipt.path("head").asText() == source.head &&
        receipt.path("pre_fingerprint").asText() == source.productionFingerprint &&
        receipt.path("post_fingerprint").asText() == source.productionFingerprint &&
        receipt.path("pre_source_verification_fingerprint").asText() == source.sourceVerificationFingerprint &&
        receipt.path("post_source_verification_fingerprint").asText() == source.sourceVerificationFingerprint &&
        receipt.path("raw_sha256").asText() == source.rawSha256) { "qualification is not a matching successful PRE/POST source build: ${mod.repository}" }
    val pre = Instant.parse(receipt.path("pre_captured_utc").asText())
    val post = Instant.parse(receipt.path("post_captured_utc").asText())
    require(!post.isBefore(pre) && !post.isAfter(Instant.now()) &&
        (qualificationNotBefore == null || !pre.isBefore(qualificationNotBefore)) &&
        (planCreated == null || !post.isAfter(planCreated))) { "qualification is stale/outside the fresh request cohort: ${mod.repository}" }
    val checks = receipt.path("checks").toList()
    require(checks.isNotEmpty() && checks.all { it.path("status").asText() == "passed" } &&
        (mod.tasks - "stageRuntimeJar").all { task -> checks.any { it.path("task").asText() == task } }) {
        "required repository verification did not pass: ${mod.repository}"
    }
    checks.forEach { check ->
        val evidence = mapper.treeToValue(check.path("evidence"), FreshInputSnapshot::class.java)
        requireSnapshot(evidence)
    }
    require(receipt.path("native_required").isBoolean &&
        (!(mod.tasks.any { it in setOf("verifyFull", "verifyWorld") }) || receipt.path("native_required").asBoolean()) &&
        if (receipt.path("native_required").asBoolean()) receipt.path("native_status").asText() == "passed"
        else receipt.path("native_status").asText() == "not-required" && !receipt.path("native_not_required_reason").asText().isBlank()) {
        "native verification cannot be missing, skipped or implicitly waived: ${mod.repository}"
    }
    require(mapper.convertValue(receipt.path("provider_sha256"), Map::class.java) == source.providerSha256 &&
        mapper.convertValue(receipt.path("gradle_properties"), Map::class.java) == source.gradleProperties) {
        "provider/property bindings differ from qualification: ${mod.repository}"
    }
    source.externalInputs.forEach(::requireSnapshot)
    require(mapper.convertValue(receipt.path("external_inputs"), List::class.java) ==
        mapper.convertValue(mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(source.externalInputs), List::class.java)) {
        "external inputs differ from qualification: ${mod.repository}"
    }
    val raw = runtimeJarOutput(repository, mod)
    require(Hashes.sha256(raw) == source.rawSha256 && jarDeclaresMod(raw, mod.modId)) { "qualified raw runtime changed: ${mod.artifact}" }
}

internal fun freshGradleProperties(source: QualifiedFreshSource, staging: Path): List<String> {
    val allowed = setOf("drinkingWaterRuntimeJar", "spicyFarmersProviderJar", "typedWaterCompileClasses",
        "typedSpiceCompileClasses", "kaleidoscopeJar", GAMEPLAY_NOTICES_PROPERTY)
    require(source.gradleProperties.keys.all { it in allowed }) { "unapproved Gradle property in fresh-source plan" }
    return source.gradleProperties.toSortedMap().map { (key, value) ->
        if (key == GAMEPLAY_NOTICES_PROPERTY) {
            require(source.repository in HUD_RUNTIME_CONSUMERS && value == "@staging/$GAMEPLAY_NOTICES_ARTIFACT" &&
                source.providerSha256[GAMEPLAY_NOTICES_ARTIFACT]?.matches(Regex("[0-9a-f]{64}")) == true) {
                "HUD runtime property must bind the exact qualified staged HUD provider of an authorized consumer"
            }
        }
        val path = if (value.startsWith("@staging/")) {
            val name = value.removePrefix("@staging/")
            require(name == Path.of(name).fileName.toString() && name in source.providerSha256) { "unsafe/unqualified staged property: $key" }
            staging.resolve(name)
        } else {
            require(source.externalInputs.any { Path.of(it.path).toAbsolutePath().normalize() == Path.of(value).toAbsolutePath().normalize() }) {
                "unqualified external Gradle property: $key"
            }
            Path.of(value)
        }
        "-P$key=${path.toAbsolutePath().normalize()}"
    }
}

internal fun thirdPartyPins(root: Path): Map<String, String> = buildMap {
    // Packaging intentionally changes the distribution version/index, but never Forge/Minecraft.
    val versions = Regex("(?ms)^\\[versions]\\s*\\n(.*?)(?=^\\[|\\z)").find(Files.readString(root.resolve("pack.toml")))
        ?: error("missing pinned pack runtime versions")
    put("pack.toml#versions", java.security.MessageDigest.getInstance("SHA-256")
        .digest(versions.groupValues[1].toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it) })
    listOf("mods", "resourcepacks", "shaderpacks", "tacz").forEach { folder ->
        val directory = root.resolve(folder)
        if (Files.isDirectory(directory)) Files.list(directory).use { files ->
            files.filter { it.name.endsWith(".pw.toml") && Files.isRegularFile(it) }.sorted().forEach {
                put(root.relativize(it).toString().replace('\\', '/'), Hashes.sha256(it))
            }
        }
    }
}

private fun requireFrozenWlm(root: Path) {
    require(frozenLaunchers.all { (name, hash) -> Hashes.sha256(root.resolve(name)) == hash }) { "accepted Build1 launchers changed" }
    require(Hashes.sha256(root.resolve("mods/$FROZEN_WLM_ARTIFACT")) == FROZEN_WLM_SHA256 &&
        Hashes.sha256(root.resolve("lineage-world-succession-and-inheritance-server.sh")) == FROZEN_SUPERVISOR_SHA256) {
        "accepted Build1 WLM binary/supervisor must remain byte-identical"
    }
}

private fun archiveMemberHash(archive: Path, suffix: String): String = java.util.zip.ZipFile(archive.toFile()).use { zip ->
    val matches = zip.entries().asSequence().filter { !it.isDirectory && it.name.endsWith(suffix) }.toList()
    require(matches.size == 1) { "expected one immutable member $suffix in $archive" }
    val digest = java.security.MessageDigest.getInstance("SHA-256")
    zip.getInputStream(matches.single()).use { input ->
        val buffer = ByteArray(65536)
        while (true) { val count = input.read(buffer); if (count < 0) break; digest.update(buffer, 0, count) }
    }
    digest.digest().joinToString("") { "%02x".format(it) }
}

internal fun validateTeleSoakReceipt(path: Path, runId: String, pair: CandidatePair, started: Instant): ValidatedRuntimeReceipt {
    val bytes = Files.readAllBytes(path)
    val receipt = mapper.readTree(bytes)
    require(Files.getLastModifiedTime(path).toInstant() >= started.truncatedTo(java.time.temporal.ChronoUnit.SECONDS) &&
        receipt.path("run_id").asText() == runId && receipt.path("tier").asText() == "tele-soak" &&
        receipt.path("status").asText() == "passed" && receipt.path("scenario_completed").asBoolean() &&
        receipt.path("required_sweep_seconds").asLong() == DIMENSION_SWEEP.seconds && receipt.path("circuits").asInt(-1) == 0 &&
        receipt.path("sweep_seconds").asDouble(Double.NaN).let { it.isFinite() && it >= DIMENSION_SWEEP.seconds }) {
        "fresh completed 30-minute TeleSoak receipt required"
    }
    val dimensions = receipt.path("registered_dimensions").map { it.asText() }
    require(dimensions.isNotEmpty() && dimensions.all { Regex("[a-z0-9_.-]+:[a-z0-9_./-]+").matches(it) } &&
        dimensions.toSet().size == dimensions.size && receipt.path("dimension_results").size() == dimensions.size) {
        "TeleSoak registered roster/per-dimension completion evidence missing"
    }
    val results = receipt.path("dimension_results").toList()
    require(results.map { it.path("dimension").asText() }.toSet() == dimensions.toSet() && results.all {
        it.path("dwell_seconds").asDouble().let { seconds -> seconds.isFinite() && seconds >= 30.0 } &&
            it.path("fresh_relocations_verified").asBoolean() &&
            it.path("completed_circuits").isArray && it.path("completed_circuits").isEmpty && it.path("tps_verified").asBoolean()
    }) { "TeleSoak did not complete a landing and recovery-verified relocation in every eligible dimension" }
    val events = path.resolveSibling("events.jsonl")
    require(receipt.path("events_sha256").asText() == Hashes.sha256(events)) { "TeleSoak receipt is not linked to its complete raw event evidence" }
    validateTeleSoakEvents(events, dimensions)
    require(receipt.path("candidates") == mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(pair.document())) {
        "TeleSoak candidate paths/hashes do not match the exact fresh pair"
    }
    requireStableCandidates(pair)
    requireAmbientAttributionEnabled(path.resolveSibling("server.log"))
    return ValidatedRuntimeReceipt.fromValidatedBytes(path, bytes)
}

internal fun validateTeleSoakEvents(path: Path, dimensions: List<String>) {
    val events = Files.readAllLines(path).filter { it.isNotBlank() }.map { mapper.readTree(it) }
    fun unique(type: String, dimension: String? = null, circuit: Int? = null): Int {
        val indices = events.indices.filter { index ->
            val event = events[index]
            event.path("type").asText() == type && (dimension == null || event.path("dimension").asText() == dimension) &&
                (circuit == null || event.path("circuit").asInt(-1) == circuit)
        }
        require(indices.size == 1) { "missing/duplicate TeleSoak $type for $dimension circuit $circuit" }
        return indices.single()
    }
    val rosterEvent = events[unique("dimension_roster")]
    val roster = rosterEvent.path("dimensions").map { it.asText() }
    val registered = rosterEvent.path("registered_dimensions").map { it.asText() }
    val excluded = rosterEvent.path("excluded_dimensions").map { it.asText() }
    val blacklist = com.goodcontent.tests.TELE_SOAK_DIMENSION_BLACKLIST
    require(roster.size == dimensions.size && roster.toSet() == dimensions.toSet() && "minecraft:overworld" in roster &&
        registered.size in 1..64 && registered.size == registered.toSet().size &&
        registered.toSet() == roster.toSet() + excluded.toSet() &&
        roster.toSet() == registered.toSet() - blacklist &&
        excluded.toSet() == registered.toSet().intersect(blacklist) && excluded.size == excluded.toSet().size) {
        "TeleSoak summary differs from the blacklisted live registered roster"
    }
    validateTeleClientEvidence(events)
    val hops = events.filter { it.path("type").asText() == "hop_started" }
    require(hops.map { it.path("dimension").asText() } == roster && hops.all { it.path("circuit").asInt(-1) == 0 } &&
        events.count { it.path("type").asText() == "relocation_started" } == roster.size &&
        events.none { it.path("type").asText() in setOf("circuit_started", "circuit_completed") }) { "unexpected/retried TeleSoak hop outside the fixed itinerary" }
    val landings = events.indices.filter { events[it].path("type").asText() == "landing_verified" }
    require(landings.size == dimensions.size * 2) { "TeleSoak must prove two fresh landings per dimension" }
    val visited = mutableMapOf<String, MutableSet<Pair<Int, Int>>>()
    val priorLocation = mutableMapOf<String, Pair<Double, Double>>()
    fun validateLanding(start: Int, arrival: Int, dimension: String) {
        val index = landings.singleOrNull { it in start + 1 until arrival }
        require(index != null && events[index].path("dimension").asText() == dimension) {
            "TeleSoak hop lacks one landing for its own dimension: $dimension"
        }
        val landing = events[index]
        val x = landing.path("x").asDouble(Double.NaN)
        val z = landing.path("z").asDouble(Double.NaN)
        val chunk = landing.path("chunk_x").asInt(Int.MIN_VALUE) to landing.path("chunk_z").asInt(Int.MIN_VALUE)
        require(dimension in dimensions && x.isFinite() && z.isFinite() && landing.path("novel_chunk").asBoolean() &&
            chunk.first == kotlin.math.floor(x / 16).toInt() && chunk.second == kotlin.math.floor(z / 16).toInt() &&
            visited.getOrPut(dimension, ::mutableSetOf).add(chunk)) {
            "TeleSoak landed in an already visited or unverified chunk: $dimension/$chunk"
        }
        val route = landing.path("route").asText()
        require(route == "remote_ungenerated_chunk" ||
            (route == "native_font" && dimension == "the_bumblezone:the_bumblezone")) {
            "TeleSoak landing route is not a controlled remote hop or authorized Font entry"
        }
        priorLocation[dimension]?.let { (beforeX, beforeZ) ->
            val actualDistance = kotlin.math.hypot(x - beforeX, z - beforeZ)
            val reported = landing.path("distance_from_previous").asDouble(Double.NaN)
            require(reported.isFinite() && kotlin.math.abs(actualDistance - reported) <= 1.0 &&
                actualDistance >= TELE_SOAK_MIN_SPACING_BLOCKS) {
                "TeleSoak relocation (including native Font entry) moved less than 10,000 blocks or reported false coordinates"
            }
        }
        priorLocation[dimension] = x to z
    }
    fun relocation(dimension: String, circuit: Int, ordinal: Int, type: String): Int = events.indices.singleOrNull { index ->
        val event = events[index]
        event.path("type").asText() == type && event.path("dimension").asText() == dimension &&
            event.path("circuit").asInt(-1) == circuit && event.path("relocation").asInt(-1) == ordinal
    } ?: error("missing/duplicate $type in $dimension circuit $circuit relocation $ordinal")
    val sweepStart = unique("sweep_started")
    require(unique("dimension_roster") < sweepStart && events[sweepStart].path("required_seconds").asLong() == DIMENSION_SWEEP.seconds)
    var priorEnd = sweepStart
    roster.forEach { dimension ->
        val circuit = 0
        run {
            val hop = unique("hop_started", dimension, circuit)
            require(priorEnd < hop) { "TeleSoak visits overlap or precede roster discovery" }
            val arrival = unique("arrival_verified", dimension, circuit)
            val stable = unique("tps_stable", dimension, circuit)
            require(hop < arrival && arrival < stable) { "TeleSoak arrival/recovery event order invalid" }
            validateLanding(hop, arrival, dimension)
            val receipts = (hop + 1 until arrival).map { events[it] }.filter { it.path("type").asText() == "client_dimension_receipt" }
            require(receipts.size == 1 && receipts.single().path("dimension").asText() == dimension &&
                receipts.single().path("server_conditional").asBoolean() &&
                (receipts.single().path("server_position_conditional").asBoolean() || dimension == "the_bumblezone:the_bumblezone") &&
                receipts.single().path("fresh_client_log_offset").asLong(-1) >= 0) {
                "each TeleSoak arrival needs one fresh server-conditioned receipt in the actual connected client"
            }
            val hopSeconds = events[arrival].path("hop_seconds").asDouble(Double.NaN)
            val recoverySeconds = events[stable].path("recovery_seconds").asDouble(Double.NaN)
            require(hopSeconds.isFinite() && recoverySeconds.isFinite() && hopSeconds >= 0 && recoverySeconds >= 30 &&
                hopSeconds + recoverySeconds <= 120.0) { "TeleSoak hop failed its unchanged 120-second arrival/TPS budget" }
            val samples = (arrival + 1 until stable).map { events[it] }.filter {
                it.path("type").asText() == "tps_sample" && it.path("dimension").asText() == dimension && it.path("circuit").asInt(-1) == circuit
            }
            require(samples.size >= 2) { "TeleSoak lacks actual recovery TPS samples" }
            var last = -1.0
            var goodSince = Double.NaN
            samples.forEach { sample ->
                val elapsed = sample.path("elapsed_seconds").asDouble(Double.NaN)
                val tps = sample.path("tps").asDouble(Double.NaN)
                require(elapsed.isFinite() && elapsed >= 0 && elapsed > last && elapsed <= recoverySeconds &&
                    tps.isFinite() && tps in 0.0..20.0001) { "invalid or stale TeleSoak TPS sample" }
                goodSince = if (tps >= 19.0) (if (goodSince.isNaN() || (last >= 0 && elapsed - last > 2.0)) elapsed else goodSince) else Double.NaN
                last = elapsed
            }
            require(goodSince.isFinite() && last - goodSince >= 30.0 && recoverySeconds - last <= 1.0) {
                "raw TPS observations do not prove 30 continuous seconds at >=19 TPS"
            }
        }
        val dwellStart = unique("dwell_started", dimension)
        val dwellEnd = unique("dwell_completed", dimension)
        val dwell = events[dwellEnd]
        require(unique("tps_stable", dimension, 0) < dwellStart && dwellStart < dwellEnd &&
            dwell.path("fresh_relocations").asInt() == 1 &&
            events[dwellStart].path("required_fresh_relocations").asInt() == 1 &&
            dwell.path("actual_seconds").asDouble(Double.NaN).let { it.isFinite() && it >= 30 }) {
            "TeleSoak relocation dwell must follow arrival and recovery"
        }
        priorEnd = dwellEnd
        run {
                val ordinal = 1
                val start = relocation(dimension, circuit, ordinal, "relocation_started")
                val arrival = relocation(dimension, circuit, ordinal, "relocation_arrival_verified")
                val stable = relocation(dimension, circuit, ordinal, "relocation_tps_stable")
                require(dwellStart < start && start < arrival && arrival < stable && stable < dwellEnd) {
                    "TeleSoak remote relocation lacks a fresh landing and TPS recovery"
                }
                validateLanding(start, arrival, dimension)
                val receipts = (start + 1 until arrival).map { events[it] }.filter {
                    it.path("type").asText() == "client_dimension_receipt" && it.path("dimension").asText() == dimension
                }
                require(receipts.size == 1 && receipts.single().path("server_conditional").asBoolean() &&
                    receipts.single().path("server_position_conditional").asBoolean() &&
                    receipts.single().path("fresh_client_log_offset").asLong(-1) >= 0) {
                    "remote relocation lacks a fresh position-conditioned receipt in the actual connected client"
                }
                val hopSeconds = events[arrival].path("hop_seconds").asDouble(Double.NaN)
                val recovery = events[stable].path("recovery_seconds").asDouble(Double.NaN)
                val samples = (arrival + 1 until stable).map { events[it] }.filter {
                    it.path("type").asText() == "relocation_tps_sample" && it.path("dimension").asText() == dimension &&
                        it.path("circuit").asInt(-1) == circuit && it.path("relocation").asInt(-1) == ordinal
                }
                require(hopSeconds.isFinite() && recovery.isFinite() && hopSeconds >= 0 && recovery >= 30 &&
                    hopSeconds + recovery <= 120.0 && samples.size >= 2) { "remote relocation failed its arrival/TPS deadline" }
                var last = -1.0
                var goodSince = Double.NaN
                samples.forEach { sample ->
                    val elapsed = sample.path("elapsed_seconds").asDouble(Double.NaN)
                    val tps = sample.path("tps").asDouble(Double.NaN)
                    require(elapsed.isFinite() && elapsed >= 0 && elapsed > last && elapsed <= recovery &&
                        tps.isFinite() && tps in 0.0..20.0001) { "invalid remote relocation TPS sample" }
                    goodSince = if (tps >= 19.0) (if (goodSince.isNaN() || (last >= 0 && elapsed - last > 2.0)) elapsed else goodSince)
                        else Double.NaN
                    last = elapsed
                }
                require(goodSince.isFinite() && last - goodSince >= 30.0 && recovery - last <= 1.0) {
                    "remote relocation lacks 30 continuously sampled seconds at >=19 TPS"
                }
        }
    }
    val complete = events[unique("tele_soak_complete")]
    val observed = java.time.Duration.between(Instant.parse(events[sweepStart].path("time").asText()),
        Instant.parse(events[priorEnd].path("time").asText()))
    require(complete.path("dimension_count").asInt() == dimensions.size && complete.path("circuits").asInt(-1) == 0 &&
        complete.path("sweep_seconds").asDouble(Double.NaN).let { it.isFinite() && it >= DIMENSION_SWEEP.seconds } &&
        observed >= DIMENSION_SWEEP) { "TeleSoak itinerary incomplete or shorter than 30 minutes" }
    val completeIndex = unique("tele_soak_complete")
    val disconnected = unique("client_disconnected")
    val saved = unique("server_saved_and_stopped")
    val validated = unique("validated")
    val cleanupIndex = unique("process_cleanup")
    val finished = unique("session_finished")
    require(priorEnd < completeIndex && completeIndex < disconnected && disconnected < saved && saved < validated && validated < cleanupIndex && cleanupIndex < finished) {
        "TeleSoak did not complete the save/validation/cleanup lifecycle in order"
    }
    val cleanup = events[cleanupIndex]
    require(cleanup.path("complete").asBoolean() && cleanup.path("surviving_pids").isArray && cleanup.path("surviving_pids").isEmpty) { "TeleSoak process cleanup did not complete" }
    require(events[finished].path("success").asBoolean()) { "TeleSoak session did not finish successfully" }
}

internal fun validateTeleClientEvidence(events: List<com.fasterxml.jackson.databind.JsonNode>,
    completionType: String = "tele_soak_complete") {
    val joined = events.indices.filter { events[it].path("type").asText() == "client_joined" }
    val completed = events.indices.filter { events[it].path("type").asText() == completionType }
    require(joined.size == 1 && completed.size == 1 && joined.single() < completed.single()) { "TeleSoak must have one uninterrupted joined client" }
    val from = joined.single(); val until = completed.single()
    var previousProof = Instant.parse(events[from].path("time").asText())
    var target: String? = null
    var awaitingArrival = false
    val markers = mutableSetOf<String>()
    var heartbeatCount = 0
    (from + 1..until).forEach { index ->
        val event = events[index]
        when (event.path("type").asText()) {
            "hop_started", "relocation_started" -> {
                target = event.path("dimension").asText()
                awaitingArrival = true
            }
            "client_disconnected", "client_joined", "reconnect", "failure" -> error("client connection failed/restarted inside TeleSoak")
            "client_dimension_receipt" -> {
                val at = Instant.parse(event.path("time").asText())
                require(awaitingArrival && event.path("dimension").asText() == target &&
                    event.path("server_conditional").asBoolean() && event.path("fresh_client_log_offset").asLong(-1) >= 0 &&
                    event.path("marker").asText().isNotBlank() && markers.add(event.path("marker").asText()) &&
                    !at.isBefore(previousProof) && java.time.Duration.between(previousProof, at) <= java.time.Duration.ofSeconds(120)) {
                    "missing/late/stale client arrival receipt"
                }
                previousProof = at
                awaitingArrival = false
            }
            "heartbeat" -> {
                val at = Instant.parse(event.path("time").asText())
                // /forge tps and fresh chunk generation can delay a sequential console probe.
                // Arrival markers are genuinely received by the client but cannot be
                // dimension-qualified until the server-position receipt arrives. The
                // 120-second arrival/TPS deadline and 30-second TPS stability window
                // remain independently checked for every hop and relocation below.
                val proofBudget = java.time.Duration.ofSeconds(if (awaitingArrival) 120 else 30)
                val dimension = event.path("verified_dimension")
                require(!at.isBefore(previousProof) && java.time.Duration.between(previousProof, at) <= proofBudget &&
                    event.path("client_received").asBoolean() && event.path("server_alive").asBoolean() &&
                    event.path("marker").asText().isNotBlank() && markers.add(event.path("marker").asText()) &&
                    (target == null || dimension.asText() == target || (awaitingArrival && dimension.isNull))) {
                    "missing/late/stale/wrong-dimension actual client heartbeat"
                }
                previousProof = at; heartbeatCount++
            }
        }
    }
    val end = Instant.parse(events[until].path("time").asText())
    require(heartbeatCount > 0 && !awaitingArrival && !end.isBefore(previousProof) &&
        java.time.Duration.between(previousProof, end) <= java.time.Duration.ofSeconds(15)) {
        "last TeleSoak heartbeat is missing or older than 15 seconds"
    }
}

private fun runFreshSourceRelease(root: Path, jobs: Int, planPath: Path, tiers: ReleaseTierSelection, producerId: String?) {
    require(jobs in 1..4)
    val runId = System.getenv("BC_TEST_RUN_ID")?.takeIf { it.matches(Regex("[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")) }
        ?: error("fresh releases require a fresh BC_TEST_RUN_ID from release.main.kts")
    val evidence = root.resolve("generated/test-evidence/$runId/release").also { it.createDirectories() }
    try {
        val authorization = requireFreshRuntimeAuthorization(System.getenv())
        val manifestPath = root.resolve("gradle/active-custom-mods.json")
        val manifestHash = Hashes.sha256(manifestPath)
        val planHash = Hashes.sha256(planPath)
        val manifest: ActiveModManifest = mapper.readValue(manifestPath.toFile())
        val plan: FreshSourcePlan = mapper.readValue(planPath.toFile())
        fun requirePlanStable() {
            require(Hashes.sha256(manifestPath) == manifestHash && Hashes.sha256(planPath) == planHash) { "fresh source plan/active manifest changed during release" }
        }
        val (qualificationNotBefore, planCreated) = validateFreshQualificationCohort(plan, System.getenv())
        validateFreshSourcePopulation(manifest, plan)
        validateFreshSourceBindings(manifest, plan, root.parent)
        fun validateSource(source: QualifiedFreshSource) {
            validateQualifiedFreshSource(root.parent.resolve("mod_source/${source.repository}"), manifest.mods.single { it.repository == source.repository },
                source, qualificationNotBefore, planCreated)
        }
        require(listOf("smoke", "overworld-tele-soak", "tele-soak").none { evidence.parent.resolve("$it/run.json").exists() }) {
            "fresh release run ID already has runtime evidence"
        }
        require(plan.thirdPartyPins.isNotEmpty() && thirdPartyPins(root) == plan.thirdPartyPins) { "third-party pins differ from qualified plan" }
        val supervisor = requireNotNull(plan.worldManagementSupervisor) { "fresh World Management supervisor qualification is required" }
        require(supervisor.kind == "file" && Path.of(supervisor.path).toAbsolutePath().normalize() ==
            root.resolve("lineage-world-succession-and-inheritance-server.sh").toAbsolutePath().normalize()) { "qualified supervisor must be the candidate pack script" }
        requireSnapshot(supervisor)
        require(plan.sources.single { it.repository == FROZEN_WLM_REPOSITORY }.externalInputs.contains(supervisor)) {
            "new World Management source qualification must bind the exact production supervisor"
        }
        require(frozenLaunchers.all { (name, hash) -> Hashes.sha256(root.resolve(name)) == hash }) {
            "accepted Build1 launcher chain changed in the candidate workspace"
        }
        val accepted = root.resolve("dist/build-1/server/better-content.zip")
        require(Hashes.sha256(accepted) == ACCEPTED_BUILD1_SERVER_SHA256 &&
            archiveMemberHash(accepted, "/mods/$FROZEN_WLM_ARTIFACT") == FROZEN_WLM_SHA256 &&
            archiveMemberHash(accepted, "/lineage-world-succession-and-inheritance-server.sh") == FROZEN_SUPERVISOR_SHA256) {
            "immutable accepted Build1 baseline is missing/changed"
        }
        val byRepository = plan.sources.associateBy { it.repository }
        val order = freshDependencyOrder(manifest.mods)
        plan.sources.forEach(::validateSource)
        val preservation = preserveWorkspace(root, evidence.resolve("pre-mutation-backup"), manifest.mods)
        val preservationProofs = workspacePreservationProofs(preservation)
        val planCopy = evidence.resolve("qualified-source-plan.json")
        Files.copy(planPath, planCopy)
        require(Hashes.sha256(planCopy) == planHash) { "source plan changed while preserving proof" }
        preserveQualificationProofs(plan, evidence.resolve("qualified-proof-copies"))
        val staging = evidence.resolve("fresh-raw-jars").also { Files.createDirectory(it) }
        val built = mutableListOf<BuiltMod>()
        val nativeLock = Path.of(System.getProperty("user.home"), ".tmp", "better-content-gradle.lock")
        Files.createDirectories(nativeLock.parent)
        order.forEach { mod ->
                val source = byRepository.getValue(mod.repository)
                val repository = root.parent.resolve("mod_source/${mod.repository}")
                validateSource(source)
                val requiredProviders = mod.dependsOn.map { name -> manifest.mods.single { it.repository == name }.artifact }.toSet()
                require(source.providerSha256.keys.containsAll(requiredProviders)) { "qualified dependency provider hashes missing: ${mod.repository}" }
                source.providerSha256.forEach { (name, hash) ->
                    require(name == Path.of(name).fileName.toString() && Hashes.sha256(staging.resolve(name)) == hash) { "fresh typed provider changed/not yet built: $name" }
                }
                val runtime = runtimeJarBuild(repository, evidence, mod)
                runLogged(repository, listOf("flock", "--wait", "1800", nativeLock.toString(),
                    repository.resolve("gradlew").toString(), "--no-daemon", "--max-workers=2",
                    "-Pkotlin.compiler.execution.strategy=in-process",
                    "--no-build-cache", "--rerun-tasks", runtime.task) +
                    freshGradleProperties(source, staging), evidence.resolve("fresh-${mod.repository}.log"),
                    providerBuildEnvironment(staging) + runtime.environment + ("BC_RELEASE_FORCE_REBUILD_ALL" to "1"),
                    supervisorRoot = root)
                validateSource(source) // Includes equality to owner-qualified raw SHA.
                val jar = staging.resolve(mod.artifact)
                Files.copy(runtime.output, jar)
                require(Hashes.sha256(jar) == source.rawSha256) { "raw output changed while copying: ${mod.repository}" }
                built += BuiltMod(mod, source.head, jar, source.rawSha256, "fresh-source")
        }
        // Providers retain their exact qualified RAW bytes until every consumer has compiled.
        plan.sources.forEach(::validateSource)
        requirePlanStable()
        // Qualification binds runtime bytes, not just classes. Fresh releases NEVER decorate JARs.
        val distributionMods = built
        distributionMods.forEach { mod ->
            require(Hashes.sha256(mod.jar) == byRepository.getValue(mod.definition.repository).rawSha256) {
                "qualified runtime bytes changed before deployment: ${mod.definition.repository}"
            }
        }
        requireSnapshot(supervisor)
        require(thirdPartyPins(root) == plan.thirdPartyPins) { "third-party pins changed before deployment" }
        validateWorkspacePreservation(preservation, root, manifest.mods) // Last admission before ANY root overwrite.
        distributionMods.forEach {
            Files.copy(it.jar, root.resolve("mods/${it.definition.artifact}"), StandardCopyOption.REPLACE_EXISTING)
        }
        retireCookingForNextRelease(root, evidence)
        requireSnapshot(supervisor)
        runLogged(root, listOf("packwiz", "refresh"), evidence.resolve("packwiz-refresh.log"))
        runLogged(root, listOf("git", "diff", "--check"), evidence.resolve("diff-check.log"))
        requirePlanStable()
        val previous = releaseDirectories(root)
        runLogged(root, listOf(root.resolve("dist.sh").toString()), evidence.resolve("dist.log"))
        val pair = locateNewRelease(root, previous)
        requireRetiredCookingAbsent(pair)
        require(thirdPartyPins(root) == plan.thirdPartyPins) { "third-party pins changed while packaging" }
        distributionMods.forEach { mod ->
            val suffix = "/mods/${mod.definition.artifact}"
            require(archiveMemberHash(pair.client, suffix) == mod.sha256) { "packaged client artifact differs: ${mod.definition.repository}" }
            if (mod.definition.artifact == PARTICLE_CLIENT_JAR) {
                java.util.zip.ZipFile(pair.server.toFile()).use { zip ->
                    require(zip.entries().asSequence().none { it.name.endsWith(suffix) }) { "client particle mod on server" }
                }
            } else {
                require(archiveMemberHash(pair.server, suffix) == mod.sha256) { "packaged server artifact differs: ${mod.definition.repository}" }
            }
        }
        require(archiveMemberHash(pair.server, "/lineage-world-succession-and-inheritance-server.sh") == supervisor.sha256 &&
            frozenLaunchers.all { (name, hash) -> archiveMemberHash(pair.server, "/$name") == hash }) { "packaged qualified WLM supervisor/launcher changed" }
        val archiveInventory = evidence.resolve("archive-members.json")
        val members = validatePackagedInventory(root, pair, manifest.mods)
        writeNewJson(archiveInventory, mapOf("schema" to "bc.archive_members.v1", "candidates" to pair.document(), "members" to members))
        val provenance = mapOf("schema" to "bc.fresh_dist_provenance.v4", "run_id" to runId, "producer_id" to producerId,
            "runtime_inputs" to "all-active-qualified-fresh-sources", "authorization_reference" to authorization,
            "observed_request_lower_bound_utc" to System.getenv("BC_FRESH_SOURCE_REQUEST_NOT_BEFORE_UTC"),
            "plan_sha256" to planHash, "manifest_sha256" to manifestHash, "plan" to plan, "mods" to distributionMods, "candidates" to pair.document(),
            "world_management_supervisor" to supervisor, "archive_inventory" to fileSnapshot(archiveInventory),
            "selected_runtime_tiers" to tiers.tiers, "visual_status" to "not_run")
        mapper.writerWithDefaultPrettyPrinter().writeValue(evidence.resolve("provenance.json").toFile(), provenance)
        ReleaseMarkers.packageReady(pair, runId, evidence.resolve("provenance.json"), archiveInventory, tiers)
        val started = Instant.now()
        val passed = linkedMapOf<String, ValidatedRuntimeReceipt>()
        val failed = linkedMapOf<String, String>()
        try {
            runIndependentTiers(tiers, passed, failed, {
                requirePlanStable(); requireSnapshot(supervisor); requireStableCandidates(pair)
            }) { tier ->
                runLogged(root, listOf(root.resolve("test.main.kts").toString(), tier, "--client", pair.client.toString(), "--server", pair.server.toString()),
                    evidence.resolve("$tier.log"), mapOf("BC_TEST_RUN_ID" to runId))
                requireStableCandidates(pair)
                val receipt = evidence.parent.resolve("$tier/run.json")
                val validated = when (tier) {
                    "tele-soak" -> validateTeleSoakReceipt(receipt, runId, pair, started)
                    "overworld-tele-soak" -> validateOverworldTeleSoakReceipt(receipt, runId, pair, started)
                    else -> validateSmokeEvidence(receipt, runId, pair, started, tier)
                }
                if (tier == "smoke") {
                    val clientBytes = validateMaterializedClientBytes(root, runId, pair, manifest.mods)
                    writeNewJson(evidence.resolve("client-binary-inventory.json"), clientBytes)
                }
                validated
            }
            requirePlanStable(); requireSnapshot(supervisor); requireStableCandidates(pair)
            if ("smoke" in passed) ReleaseMarkers.ready(pair, runId, tiers, passed)
            ReleaseMarkers.result(evidence, runId, tiers, passed, null)
        } catch (error: Exception) {
            val message = error.message ?: error.toString()
            ReleaseMarkers.result(evidence, runId, tiers, passed, message, failed)
            throw error
        }
        println("fresh-source package: ${pair.release.resolve("package-ready.json")}")
        if ("smoke" in passed) println("fresh-source Smoke-ready: ${pair.release.resolve("ready.json")}")
    } catch (error: Exception) {
        mapper.writerWithDefaultPrettyPrinter().writeValue(evidence.resolve("fresh-release-result.json").toFile(), mapOf(
            "schema" to "bc.fresh_release_result.v1", "run_id" to runId, "status" to if (error is FreshReleaseBlocked) "blocked" else "failed",
            "failure" to error.stackTraceToString(), "updated_at" to Instant.now().toString()))
        System.err.println("fresh release failed/blocked: evidence and pre-mutation backup retained; workspace may remain staged after deployment; no automatic rollback")
        throw error
    }
}

internal data class WorkspaceItem(val path: String, val kind: String, val mode: Int? = null, val sha256: String? = null,
    val size: Long = 0, val linkTarget: String? = null, val referentSha256: String? = null, val referentMode: Int? = null)
internal data class WorkspacePreservation(val schema: String, val root: String, val capturedAt: String, val gitStatus: String, val items: List<WorkspaceItem>)
private fun unixMode(path: Path): Int = (Files.getAttribute(path, "unix:mode", java.nio.file.LinkOption.NOFOLLOW_LINKS) as Number).toInt()
private fun safeRelative(relative: String): Path = Path.of(relative).also {
    require(!it.isAbsolute && relative.isNotBlank() && it.none { part -> part.toString() in setOf(".", "..") }) { "unsafe preservation path: $relative" }
}
private fun workspacePaths(root: Path, mods: List<ActiveMod>): List<String> {
    val paths = linkedSetOf("mods", "pack.toml", "index.toml", ".packwizignore", "gradle/active-custom-mods.json", "run.sh", "run-forge.sh", "lineage-world-succession-and-inheritance-server.sh", "package.sh", "dist.sh")
    mods.forEach { paths += "mods/${it.artifact}" }
    Files.list(root).use { files -> files.filter { it.name.endsWith(".sh") || it.name.endsWith(".main.kts") }.forEach { paths += it.name } }
    listOf("mods", "resourcepacks", "shaderpacks", "tacz").forEach { folder ->
        val directory = root.resolve(folder)
        require(!Files.isSymbolicLink(directory)) { "preservation refuses external/symlinked content root: $folder" }
        if (Files.isDirectory(directory)) Files.walk(directory).use { files -> files.forEach { path ->
            if (folder == "mods" || path.name.endsWith(".pw.toml")) paths += root.relativize(path).toString().replace('\\', '/')
        } }
    }
    return paths.sorted()
}
private fun workspaceItems(root: Path, mods: List<ActiveMod>): List<WorkspaceItem> = workspacePaths(root, mods).map { relative ->
    val path = root.resolve(safeRelative(relative))
    when {
        Files.isSymbolicLink(path) -> {
            require(!Files.isDirectory(path)) { "cannot preserve an unbounded symlinked content directory: $relative" }
            val target = Files.readSymbolicLink(path).toString()
            WorkspaceItem(relative, "symlink", unixMode(path),
                java.security.MessageDigest.getInstance("SHA-256").digest(target.toByteArray(Charsets.UTF_8)).joinToString("") { "%02x".format(it) },
                target.toByteArray(Charsets.UTF_8).size.toLong(), target,
                if (Files.isRegularFile(path)) Hashes.sha256(path) else null, if (Files.isRegularFile(path)) unixMode(path.toRealPath()) else null)
        }
        !Files.exists(path, java.nio.file.LinkOption.NOFOLLOW_LINKS) -> WorkspaceItem(relative, "absent")
        Files.isDirectory(path) -> WorkspaceItem(relative, "directory", unixMode(path))
        Files.isRegularFile(path) -> WorkspaceItem(relative, "file", unixMode(path), Hashes.sha256(path), Files.size(path))
        else -> error("unsupported user-owned filesystem object: $path")
    }
}
internal fun preserveWorkspace(root: Path, destination: Path, mods: List<ActiveMod>): Path {
    require(Files.isRegularFile(root.resolve("pack.toml")) && Files.isRegularFile(root.resolve("index.toml"))) { "mandatory pack/index metadata missing; preservation cannot proceed" }
    val items = workspaceItems(root, mods)
    val status = capture(root, listOf("git", "--no-optional-locks", "status", "--porcelain=v1", "-z"))
    Files.createDirectory(destination) // Never overwrite an earlier complete or failed backup.
    val receipt = WorkspacePreservation("bc.pre_mutation_workspace.v1", root.toAbsolutePath().normalize().toString(), Instant.now().toString(), status, items)
    items.forEach { item ->
        val relative = safeRelative(item.path)
        val original = root.resolve(relative)
        val copy = destination.resolve("files").resolve(relative)
        when (item.kind) {
            "directory" -> Files.createDirectories(copy)
            "file" -> {
                copy.parent.createDirectories(); Files.copy(original, copy, StandardCopyOption.COPY_ATTRIBUTES)
                Files.setAttribute(copy, "unix:mode", item.mode!!)
                require(Hashes.sha256(copy) == item.sha256 && Files.size(copy) == item.size && unixMode(copy) == item.mode) { "backup bytes/mode changed while copying ${item.path}" }
            }
            "symlink" -> {
                copy.parent.createDirectories(); Files.createSymbolicLink(copy, Path.of(item.linkTarget!!))
                require(unixMode(copy) == item.mode) { "cannot preserve symlink mode" }
                if (item.referentSha256 != null) {
                    val referent = destination.resolve("referents").resolve(relative)
                    referent.parent.createDirectories(); Files.copy(original, referent, StandardCopyOption.COPY_ATTRIBUTES)
                    Files.setAttribute(referent, "unix:mode", item.referentMode!!)
                    require(Hashes.sha256(referent) == item.referentSha256 && unixMode(referent) == item.referentMode) { "symlink referent changed during preservation" }
                }
            }
            "absent" -> Unit
            else -> error("unknown preservation object")
        }
    }
    items.filter { it.kind == "directory" }.sortedByDescending { it.path.length }.forEach {
        Files.setAttribute(destination.resolve("files").resolve(it.path), "unix:mode", it.mode!!)
    }
    val path = destination.resolve("receipt.json")
    writeNewJson(path, receipt)
    validateWorkspacePreservation(path, root, mods)
    require(items.none { it.kind == "symlink" && (it.path in setOf("pack.toml", "index.toml", ".packwizignore") || it.path.endsWith(".pw.toml")) }) {
        "packwiz-write metadata is symlinked; backup preserved, but release refuses external referent mutation"
    }
    return path
}
internal fun validateWorkspacePreservation(receiptPath: Path, originalRoot: Path? = null, mods: List<ActiveMod> = emptyList()) {
    val receipt: WorkspacePreservation = mapper.readValue(receiptPath.toFile())
    require(receipt.schema == "bc.pre_mutation_workspace.v1" && receipt.items.isNotEmpty() && receipt.items.map { it.path }.toSet().size == receipt.items.size)
    val destination = receiptPath.parent
    receipt.items.forEach { item ->
        val relative = safeRelative(item.path)
        val copy = destination.resolve("files").resolve(relative)
        when (item.kind) {
            "file" -> require(Files.isRegularFile(copy) && !Files.isSymbolicLink(copy) && Hashes.sha256(copy) == item.sha256 && Files.size(copy) == item.size && unixMode(copy) == item.mode)
            "directory" -> require(Files.isDirectory(copy) && !Files.isSymbolicLink(copy) && unixMode(copy) == item.mode)
            "symlink" -> {
                require(Files.isSymbolicLink(copy) && Files.readSymbolicLink(copy).toString() == item.linkTarget && unixMode(copy) == item.mode)
                if (item.referentSha256 != null) {
                    val referent = destination.resolve("referents").resolve(relative)
                    require(Files.isRegularFile(referent) && !Files.isSymbolicLink(referent) && Hashes.sha256(referent) == item.referentSha256 && unixMode(referent) == item.referentMode)
                }
            }
            "absent" -> require(!Files.exists(copy, java.nio.file.LinkOption.NOFOLLOW_LINKS))
            else -> error("unknown preservation kind")
        }
    }
    if (originalRoot != null) require(receipt.root == originalRoot.toAbsolutePath().normalize().toString() && workspaceItems(originalRoot, mods) == receipt.items) {
        "user-owned files/types/modes/file set changed since preservation; refusing overwrite"
    }
}
private fun workspacePreservationProofs(receipt: Path): List<FreshInputSnapshot> = listOf(fileSnapshot(receipt)) +
    Files.walk(receipt.parent).use { files -> files.filter { Files.isRegularFile(it, java.nio.file.LinkOption.NOFOLLOW_LINKS) && it != receipt }.sorted().toList().map(::fileSnapshot) }

internal data class ArchiveMember(val side: String, val path: String, val size: Long, val sha256: String, val category: String)
private const val BUILD1_RUN = "20261026T130136Z-2932883"
private const val BUILD1_CLIENT_SHA = "56d082d6aa8c5b4848077fd1e8b30469be2a928a717cc707978c46db252d036b"
internal class VisualReviewRequired(val pending: Path) : IllegalStateException("blocked: real independent in-world visual review required; pending=$pending")

private fun fileSnapshot(path: Path) = FreshInputSnapshot(path.toAbsolutePath().normalize().toString(), Hashes.sha256(path))
private fun writeNewJson(path: Path, value: Any) {
    path.parent.createDirectories()
    publishImmutableFile(path, mapper.writerWithDefaultPrettyPrinter().writeValueAsBytes(value))
}
private fun streamHash(input: java.io.InputStream, algorithm: String = "SHA-256"): String {
    val digest = java.security.MessageDigest.getInstance(algorithm)
    val buffer = ByteArray(65536)
    while (true) { val n = input.read(buffer); if (n < 0) break; digest.update(buffer, 0, n) }
    return digest.digest().joinToString("") { "%02x".format(it) }
}
private fun customBinary(name: String, mods: List<ActiveMod>, open: () -> java.io.InputStream): Boolean {
    // The accepted historical bundle contains Cooking. Its removal is a custom
    // mod retirement, not an unauthorized third-party binary deletion.
    if (name == RETIRED_COOKING_ARTIFACT || mods.any { it.artifact == name }) return true
    // Only inspect plausible renamed custom JARs, not thousands of third-party class entries.
    if (mods.none { name.startsWith(it.repository + "-") || name.startsWith(it.artifact.replace(Regex("-[0-9].*\\.jar$"), "") + "-") }) return false
    return java.util.jar.JarInputStream(open()).use { jar ->
        while (true) {
            val entry = jar.nextJarEntry ?: break
            if (entry.name == SOURCE_METADATA_ENTRY) {
                val properties = java.util.Properties().apply { load(jar) }
                return@use mods.any { it.repository == properties.getProperty("repository") && it.modId == properties.getProperty("mod_id") }
            }
        }
        false
    }
}
internal fun archiveMembers(archive: Path, side: String, mods: List<ActiveMod>): List<ArchiveMember> = java.util.zip.ZipFile(archive.toFile()).use { zip ->
    val names = mutableSetOf<String>()
    zip.entries().asSequence().map { entry ->
        val name = entry.name
        val clean = name.removeSuffix("/")
        require(name.isNotBlank() && !name.startsWith("/") && !Regex("^[A-Za-z]:").containsMatchIn(name) && '\\' !in name && clean.split('/').none { it in setOf("", ".", "..") } && names.add(name)) {
            "duplicate/unsafe archive member: $name"
        }
        val binary = clean.lowercase().let { it.endsWith(".jar") || it.endsWith(".so") || it.endsWith(".dll") || it.endsWith(".dylib") || it.endsWith(".exe") }
        val custom = clean.contains("/mods/") && clean.endsWith(".jar") && customBinary(clean.substringAfterLast('/'), mods) { zip.getInputStream(entry) }
        val category = when {
            entry.isDirectory -> "directory"
            custom -> "custom"
            binary -> "third-party-binary"
            clean.endsWith(".sh") || clean.endsWith(".bat") || clean.endsWith(".ps1") -> "script"
            clean.split('/').any { it in setOf("config", "defaultconfigs", "server-config") } -> "config"
            else -> "resource-or-metadata"
        }
        ArchiveMember(side, name, entry.size, zip.getInputStream(entry).use { streamHash(it) }, category)
    }.sortedBy { it.path }.toList()
}
internal fun requireUnchangedThirdParty(baseline: List<ArchiveMember>, candidate: List<ArchiveMember>) {
    fun binaries(members: List<ArchiveMember>) = members.filter { it.category == "third-party-binary" }.associate { (it.side to it.path) to it.sha256 }
    require(binaries(baseline) == binaries(candidate)) { "third-party binary added/deleted/upgraded; no exception is authorized" }
}
internal fun validateOrdinaryReleaseMembers(pair: CandidatePair, built: List<BuiltMod>): List<ArchiveMember> {
    val mods = built.map { it.definition }
    val expected = built.associate { it.definition.artifact to it.sha256 }
    require(expected.size == built.size) { "duplicate accepted staged artifact name" }
    val members = archiveMembers(pair.client, "client", mods) + archiveMembers(pair.server, "server", mods)
    requireCustomMembers(members, expected, "accepted staged artifact")
    val expectedPaths = expected.keys.flatMap { artifact ->
        listOf("client" to "overrides/mods/$artifact") +
            if (artifact == PARTICLE_CLIENT_JAR) emptyList() else listOf("server" to "good-content-server/mods/$artifact")
    }.toSet()
    require(members.filter { it.category == "custom" }.map { it.side to it.path }.toSet() == expectedPaths) {
        "packaged custom runtime JAR placement differs from the accepted staged inventory"
    }
    return members
}

internal fun requireRawCustomMembers(members: List<ArchiveMember>, expected: Map<String, String>) =
    requireCustomMembers(members, expected, "qualified RAW artifact")

private fun requireCustomMembers(members: List<ArchiveMember>, expected: Map<String, String>, description: String) {
    listOf("client", "server").forEach { side -> expected.forEach { (artifact, sha) ->
        val matches = members.filter { it.side == side && it.path.endsWith("/mods/$artifact") }
        if (side == "server" && artifact == PARTICLE_CLIENT_JAR) {
            require(matches.isEmpty()) { "client particle mod on server" }
        } else {
            require(matches.size == 1 && matches.single().sha256 == sha && matches.single().category == "custom") { "packaged JAR is not the $description: $side/$artifact" }
        }
    } }
}
private fun embeddedLock(archive: Path): com.fasterxml.jackson.databind.JsonNode = java.util.zip.ZipFile(archive.toFile()).use { zip ->
    // The pinned Build 1 archive predates the namespace change; its bytes must not change.
    val entry = if (archive.name == "better-content.zip") "better-content-artifacts.json" else "good-content-artifacts.json"
    mapper.readTree(zip.getInputStream(zip.getEntry(entry) ?: error("client archive lacks immutable artifact lock")))
}
private fun validateArtifactLocks(baseline: Path, candidate: Path) {
    val before = embeddedLock(baseline); val after = embeddedLock(candidate)
    require(before.path("schema").asText() == "bc.client_artifacts.v1" && before == after) { "client remote artifact lock changed; no third-party exception is authorized" }
}
private fun validatePackagedInventory(root: Path, pair: CandidatePair, mods: List<ActiveMod>): List<ArchiveMember> {
    val oldClient = root.resolve("dist/build-1/client/better-content.zip")
    val oldServer = root.resolve("dist/build-1/server/better-content.zip")
    require(Hashes.sha256(oldClient) == BUILD1_CLIENT_SHA && Hashes.sha256(oldServer) == ACCEPTED_BUILD1_SERVER_SHA256) { "accepted Build1 archive bytes changed" }
    validateArtifactLocks(oldClient, pair.client)
    val baseline = archiveMembers(oldClient, "client", mods) + archiveMembers(oldServer, "server", mods)
    val candidate = archiveMembers(pair.client, "client", mods) + archiveMembers(pair.server, "server", mods)
    requireUnchangedThirdParty(baseline, candidate)
    return candidate
}
private fun clientJarBytes(directory: Path, mods: List<ActiveMod>): Map<String, String> {
    require(Files.isDirectory(directory)) { "actual materialized client mods missing: $directory" }
    return Files.list(directory).use { files -> files.filter { it.name.endsWith(".jar") }.sorted().toList().associate { file ->
        require(Files.isRegularFile(file) && !Files.isSymbolicLink(file)) { "client JAR must be an actual regular file" }
        file.name to Hashes.sha256(file)
    } }.filterKeys { name -> !customBinary(name, mods) { Files.newInputStream(directory.resolve(name)) } }
}
private fun validateMaterializedClientBytes(root: Path, runId: String, pair: CandidatePair, mods: List<ActiveMod>): Map<String, Any> {
    val oldPair = CandidatePair(root.resolve("dist/build-1"), root.resolve("dist/build-1/client/better-content.zip"), root.resolve("dist/build-1/server/better-content.zip"), BUILD1_CLIENT_SHA, ACCEPTED_BUILD1_SERVER_SHA256)
    validateSmokeEvidence(root.resolve("generated/test-evidence/$BUILD1_RUN/smoke/run.json"), BUILD1_RUN, oldPair, Instant.EPOCH)
    validateSmokeEvidence(root.resolve("generated/test-evidence/$runId/smoke/run.json"), runId, pair, Instant.EPOCH)
    val baselineRoot = root.resolve("generated/test-evidence/$BUILD1_RUN/smoke/fixture/client")
    val candidateRoot = root.resolve("generated/test-evidence/$runId/smoke/fixture/client")
    val lock = embeddedLock(oldPair.client)
    if (!Files.isDirectory(baselineRoot.resolve("mods")) || !Files.isDirectory(candidateRoot.resolve("mods"))) {
        throw FreshReleaseBlocked("actual accepted/candidate Smoke client byte fixture is missing; metadata alone cannot qualify client binaries")
    }
    listOf(baselineRoot, candidateRoot).forEach { client -> lock.path("artifacts").forEach { artifact ->
        val relative = artifact.path("path").asText()
        require(relative.isNotBlank() && !Path.of(relative).isAbsolute && relative.split('/').none { it == ".." }) { "unsafe client lock path" }
        val algorithm = when (artifact.path("hash_format").asText()) { "sha1" -> "SHA-1"; "sha256" -> "SHA-256"; "sha512" -> "SHA-512"; else -> error("client lock lacks cryptographic byte hash") }
        require(Files.newInputStream(client.resolve(relative)).use { streamHash(it, algorithm) } == artifact.path("hash").asText()) { "materialized client differs from accepted locked bytes: $relative" }
    } }
    val oldMembers = archiveMembers(oldPair.client, "client", mods).filter { it.path.contains("/mods/") && it.path.endsWith(".jar") }
    val lockedMods = lock.path("artifacts").map { it.path("path").asText() }.filter { it.startsWith("mods/") }.map { it.substringAfterLast('/') }.toSet()
    val oldOverrides = oldMembers.associate { it.path.substringAfterLast('/') to it.sha256 }
    Files.list(baselineRoot.resolve("mods")).use { files -> files.filter { it.name.endsWith(".jar") }.forEach { file ->
        require(file.name in lockedMods || oldOverrides[file.name] == Hashes.sha256(file)) { "baseline client JAR lacks accepted lock/archive provenance: ${file.name}" }
    } }
    oldOverrides.forEach { (name, sha) -> require(Hashes.sha256(baselineRoot.resolve("mods/$name")) == sha) { "accepted custom/direct client binary changed: $name" } }
    val custom = mods.associate { mod ->
        val sha = Hashes.sha256(candidateRoot.resolve("mods/${mod.artifact}"))
        require(sha == archiveMemberHash(pair.client, "/mods/${mod.artifact}")) { "Smoke did not use the exact packaged custom runtime: ${mod.artifact}" }
        mod.artifact to sha
    }
    val baseline = clientJarBytes(baselineRoot.resolve("mods"), mods)
    val candidate = clientJarBytes(candidateRoot.resolve("mods"), mods)
    require(baseline.isNotEmpty() && baseline == candidate) { "actual candidate client-only/third-party JAR bytes added/deleted/changed" }
    return mapOf("schema" to "bc.client_binary_inventory.v1", "run_id" to runId, "candidates" to pair.document(),
        "baseline_run_id" to BUILD1_RUN, "baseline_client" to baselineRoot.toString(), "candidate_client" to candidateRoot.toString(),
        "third_party_sha256" to candidate, "custom_sha256" to custom, "artifact_lock" to lock)
}
private fun preserveQualificationProofs(plan: FreshSourcePlan, destination: Path): List<FreshInputSnapshot> {
    val inputs = plan.sources.flatMap { source ->
        val receipt = mapper.readTree(Path.of(source.qualification.path).toFile())
        listOf(source.qualification) + receipt.path("checks").map { mapper.treeToValue(it.path("evidence"), FreshInputSnapshot::class.java) }
    }
    destination.createDirectories()
    return inputs.mapIndexed { index, input ->
        require(input.kind == "file"); requireSnapshot(input)
        val copy = destination.resolve("$index-${Path.of(input.path).fileName}")
        Files.copy(Path.of(input.path), copy)
        require(Hashes.sha256(copy) == input.sha256) { "qualification evidence changed while sealing" }
        fileSnapshot(copy)
    }
}
private fun createVisualPending(evidence: Path, runId: String, pair: CandidatePair, started: Instant, sourceProofs: List<FreshInputSnapshot>): Path {
    val smoke = evidence.parent.resolve("smoke/run.json"); val tele = evidence.parent.resolve("tele-soak/run.json")
    val proofs = sourceProofs + listOf(evidence.resolve("provenance.json"), evidence.resolve("archive-members.json"), evidence.resolve("client-binary-inventory.json"),
        smoke, smoke.resolveSibling("events.jsonl"), tele, tele.resolveSibling("events.jsonl")).map(::fileSnapshot)
    val worlds = listOf(smoke, tele).map { receipt ->
        val validated = Files.readAllLines(receipt.resolveSibling("events.jsonl")).map { mapper.readTree(it) }.single { it.path("type").asText() == "validated" }
        Path.of(validated.path("world_save").asText()).toAbsolutePath().normalize().parent.toString()
    }
    val path = evidence.resolve("pending-visual.json")
    writeNewJson(path, mapOf("schema" to "bc.fresh_pending_visual.v1", "status" to "awaiting-visual", "run_id" to runId,
        "created_at" to Instant.now().toString(), "runtime_started_at" to started.toString(), "candidates" to pair.document(),
        "proofs" to proofs, "runtime_worlds" to worlds))
    return path
}

internal data class VisualAcceptance(val sessionId: String, val world: String, val ownershipId: String, val reviewerId: String,
                                     val bindings: List<FreshInputSnapshot>)
internal data class VisualWorldClaim(val sessionId: String, val world: Path, val ownershipId: String)

private fun VisualAcceptance.worldClaim() = VisualWorldClaim(sessionId, Path.of(world), ownershipId)

private fun visualWorldIdentity(world: Path): String {
    val marker = world.toRealPath().resolve(".bc-visual-world-id")
    require(Files.isRegularFile(marker) && !Files.isSymbolicLink(marker)) { "owned visual world lacks its immutable ownership marker" }
    return Files.readString(marker).trim().also {
        require(it.matches(Regex("[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}"))) { "invalid owned visual world identity" }
    }
}
internal fun verifyVisualWorldClaim(sessionPath: Path, session: com.fasterxml.jackson.databind.JsonNode,
                                    candidates: com.fasterxml.jackson.databind.JsonNode): VisualWorldClaim {
    val sessionId = session.path("run_id")
    val worldField = session.path("world_directory")
    val ownership = session.path("world_ownership_id")
    require(session.path("schema").asText() == "bc.in_world_visual_session.v1" && session.path("candidates") == candidates &&
        sessionId.isTextual && sessionId.textValue().isNotBlank() && worldField.isTextual && worldField.textValue().isNotBlank() &&
        ownership.isTextual) { "visual capture has no verified world claim for this candidate" }
    val world = Path.of(worldField.textValue()).toRealPath()
    val parent = sessionPath.toRealPath().parent
    require(Files.isDirectory(world) && world != parent && world.startsWith(parent) && visualWorldIdentity(world) == ownership.textValue()) {
        "visual session is not bound to its actual owned world marker"
    }
    return VisualWorldClaim(sessionId.textValue(), world, ownership.textValue())
}

private fun attemptedVisualWorld(reviewPath: Path, pair: CandidatePair): VisualWorldClaim {
    val review = mapper.readTree(reviewPath.toFile())
    val snapshot = mapper.treeToValue(review.path("capture_session"), FreshInputSnapshot::class.java)
    require(snapshot.kind == "file")
    requireSnapshot(snapshot)
    val sessionPath = Path.of(snapshot.path)
    val session = mapper.readTree(sessionPath.toFile())
    return verifyVisualWorldClaim(sessionPath, session, mapper.valueToTree(pair.document()))
}

internal fun recordVisualAttempt(attempts: Path, reviewPath: Path, status: String, claim: VisualWorldClaim?): Path {
    require(status == "failed" || status == "validated" && claim != null)
    // Unverified submissions are diagnostic only and cannot become replay blockers.
    val directory = if (claim == null) attempts.resolveSibling("${attempts.fileName}-submissions") else attempts
    val path = directory.resolve("${java.util.UUID.randomUUID()}.json")
    val identity = if (claim == null) emptyMap() else mapOf("visual_session_id" to claim.sessionId,
        "world_ownership_id" to claim.ownershipId, "world_directory" to claim.world.toString())
    writeNewJson(path, mapOf("created_at" to Instant.now().toString(), "status" to status,
        "review_path" to reviewPath.toAbsolutePath().normalize().toString()) + identity)
    return path
}

internal fun requireUnusedVisualWorld(attempts: Path, sessionId: String, world: Path, ownershipId: String) {
    require(sessionId.isNotBlank() && Files.isDirectory(world))
    val actualWorld = world.toRealPath()
    require(visualWorldIdentity(actualWorld) == ownershipId) { "visual ownership marker differs from attested identity" }
    Files.list(attempts).use { files -> files.forEach { prior ->
        require(Files.isRegularFile(prior) && !Files.isSymbolicLink(prior)) { "unexpected visual attempt ledger object" }
        val old = mapper.readTree(prior.toFile())
        val oldSession = old.path("visual_session_id").asText()
        val oldIdentity = old.path("world_ownership_id").asText()
        require(oldSession.isNotBlank() && oldIdentity.isNotBlank()) { "prior attempt lacks immutable session/world identity" }
        val oldWorld = Path.of(old.path("world_directory").asText()).toRealPath()
        require(visualWorldIdentity(oldWorld) == oldIdentity) { "prior failed world was removed or its ownership marker changed" }
        require(oldSession != sessionId && oldWorld != actualWorld && oldIdentity != ownershipId) { "prior/failed visual world or copied ownership marker cannot be reused" }
    } }
}
private val visualActorId = Regex("(?:human|agent):[a-z0-9][a-z0-9_.@/-]{0,127}")

internal fun releaseProducerId(environment: Map<String, String>): String? =
    environment["BC_RELEASE_PRODUCER_ID"]?.also { require(visualActorId.matches(it)) { "invalid stable release producer identity" } }

internal fun requireIndependentVisualReviewer(producerId: String?, reviewer: com.fasterxml.jackson.databind.JsonNode): String {
    require(producerId != null && visualActorId.matches(producerId)) { "packaging provenance lacks a stable producer identity for visual review" }
    val id = reviewer.path("id").textValue()
    require(id != null && visualActorId.matches(id) && id.substringBefore(':') == reviewer.path("kind").asText()) {
        "visual reviewer must provide a stable identity matching the approved reviewer kind"
    }
    require(id != producerId) { "visual reviewer must be independent of the recorded candidate producer" }
    return id
}

private fun readBoundVisualProvenance(path: Path, sha: String): com.fasterxml.jackson.databind.JsonNode {
    val bytes = Files.readAllBytes(path)
    require(Hashes.sha256(bytes) == sha) { "visual package producer/source provenance changed" }
    return mapper.readTree(bytes)
}

internal fun validateVisualReview(path: Path, runId: String, pair: CandidatePair, pendingCreated: Instant,
                                  forbiddenWorlds: Set<String>, producerId: String?): VisualAcceptance {
    val reviewBytes = Files.readAllBytes(path)
    val reviewSnapshot = FreshInputSnapshot(path.toAbsolutePath().normalize().toString(), Hashes.sha256(reviewBytes))
    val review = mapper.readTree(reviewBytes)
    val schema = review.path("schema").asText()
    val roleNeutral = schema == "bc.in_world_visual_review.v2"
    require((schema == "bc.in_world_visual_review.v1" || roleNeutral) && review.path("status").asText() == "passed" &&
        review.path("release_run_id").asText() == runId && review.path("candidates") == mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(pair.document())) { "independent visual review is missing or for a different exact candidate" }
    val reviewer = review.path("reviewer")
    // v1 remains human-only. v2 records the actual authorized reviewer, never a fabricated human attestation.
    require(!roleNeutral || (!review.has("human_approved") && !reviewer.has("human_approved") &&
        review.path("screenshots").none { it.has("human_approved") })) { "v2 requires role-neutral approvals, not human approval flags" }
    val approvalField = if (roleNeutral) "review_approved" else "human_approved"
    val approved = review.path(approvalField)
    require(reviewer.path("kind").asText() in (if (roleNeutral) setOf("human", "agent") else setOf("human")) &&
        reviewer.path("name").asText().isNotBlank() && reviewer.path("approval_reference").asText().isNotBlank() &&
        (!roleNeutral || approved.isBoolean) && approved.asBoolean()) { "actual independent visual approval with reviewer identity/reference is required; receipt structure cannot infer it" }
    val reviewerId = requireIndependentVisualReviewer(producerId, reviewer)
    val sessionSnapshot = mapper.treeToValue(review.path("capture_session"), FreshInputSnapshot::class.java)
    requireSnapshot(sessionSnapshot)
    val sessionPath = Path.of(sessionSnapshot.path).toAbsolutePath().normalize()
    val session = mapper.readTree(sessionPath.toFile())
    val (sessionId, worldPath, ownershipId) = verifyVisualWorldClaim(sessionPath, session, review.path("candidates"))
    val world = worldPath.toString()
    val started = Instant.parse(session.path("started_at").asText())
    val finished = Instant.parse(session.path("completed_at").asText())
    val reviewed = Instant.parse(reviewer.path("reviewed_at").asText())
    require(session.path("schema").asText() == "bc.in_world_visual_session.v1" && session.path("status").asText() == "passed" &&
        session.path("candidates") == review.path("candidates") && sessionId.isNotBlank() && sessionId != runId &&
        session.path("fresh_world").asBoolean() && session.path("world_reused").isBoolean && !session.path("world_reused").asBoolean() &&
        session.path("synthetic_mouse_input").isBoolean && !session.path("synthetic_mouse_input").asBoolean() &&
        session.path("world_ownership_id").asText().matches(Regex("[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}")) &&
        worldPath.startsWith(sessionPath.parent.toRealPath()) &&
        world !in forbiddenWorlds.map { Path.of(it).toRealPath().toString() } &&
        !started.isBefore(pendingCreated) && !finished.isBefore(started) && !reviewed.isBefore(finished) && !reviewed.isAfter(Instant.now())) {
        "visual session must be a new successful owned in-world client session without synthetic mouse input, never a reused/failed runtime world"
    }
    val inputLog = mapper.treeToValue(session.path("input_log"), FreshInputSnapshot::class.java)
    val events = mapper.treeToValue(session.path("events"), FreshInputSnapshot::class.java)
    require(inputLog.kind == "file" && events.kind == "file"); requireSnapshot(inputLog); requireSnapshot(events)
    require(Path.of(inputLog.path).toRealPath().startsWith(sessionPath.parent.toRealPath()) && Path.of(events.path).toRealPath().startsWith(sessionPath.parent.toRealPath()))
    val raw = Files.readAllLines(Path.of(events.path)).filter { it.isNotBlank() }.map { mapper.readTree(it) }
    require(raw.count { it.path("type").asText() == "client_joined" } == 1 &&
        raw.count { it.path("type").asText() == "session_finished" } == 1 && raw.single { it.path("type").asText() == "session_finished" }.path("success").asBoolean() &&
        raw.none { it.path("type").asText() in setOf("failure", "reconnect", "synthetic_mouse_input") } &&
        raw.any { it.path("type").asText() == "validated" && Path.of(it.path("world_save").asText()).toAbsolutePath().normalize().parent.toString() == world } &&
        raw.any { it.path("type").asText() == "process_cleanup" && it.path("complete").asBoolean() && it.path("surviving_pids").isArray && it.path("surviving_pids").isEmpty }) {
        "visual world must have actual successful join/save/validation/cleanup evidence"
    }
    val lifecycle = listOf("client_joined", "client_disconnected", "server_saved_and_stopped", "validated", "process_cleanup", "session_finished").map { type ->
        raw.indices.filter { raw[it].path("type").asText() == type }.also { require(it.size == 1) { "visual session lifecycle incomplete/retried" } }.single()
    }
    require(lifecycle.zipWithNext().all { (a, b) -> a < b }) { "visual session save/cleanup lifecycle out of order" }
    require(reviewer.path("input_log_reviewed").asBoolean() && reviewer.path("screenshots_reviewed_in_world").asBoolean()) { "reviewer must review actual screenshots AND input log provenance" }
    val screenshots = review.path("screenshots").toList()
    val required = setOf("plants", "trees", "bottle-fluid", "kettle-gui", "badge")
    require(screenshots.map { it.path("category").asText() }.toSet() == required) { "missing or unsupported required in-world visual category" }
    val screenshotBindings = screenshots.map { image ->
        val captured = Instant.parse(image.path("captured_at").asText())
        val snapshot = mapper.treeToValue(image.path("file"), FreshInputSnapshot::class.java)
        val imagePath = Path.of(snapshot.path).toRealPath()
        val imageApproved = image.path(approvalField)
        require(imagePath.startsWith(sessionPath.parent.toRealPath()) && image.path("capture_kind").asText() == "live-client-screenshot" &&
            image.path("context").asText() == "in-world" && (!roleNeutral || imageApproved.isBoolean) && imageApproved.asBoolean() &&
            !captured.isBefore(started) && !captured.isAfter(finished)) { "static art/title-only/out-of-session screenshot cannot satisfy visual acceptance" }
        requireSnapshot(snapshot)
        val decoded = javax.imageio.ImageIO.read(imagePath.toFile())
        require(imagePath.name.endsWith(".png", ignoreCase = true) && decoded != null && decoded.width >= 320 && decoded.height >= 180) { "actual full client PNG screenshot required" }
        snapshot
    }
    require(screenshotBindings.map { it.path }.toSet().size == screenshotBindings.size && screenshotBindings.map { it.sha256 }.toSet().size == screenshotBindings.size) { "each visual view must reference an independently captured screenshot file" }
    requireStableCandidates(pair)
    return VisualAcceptance(sessionId, world, ownershipId, reviewerId,
        listOf(reviewSnapshot, sessionSnapshot, inputLog, events, fileSnapshot(worldPath.resolve(".bc-visual-world-id"))) + screenshotBindings)
}

internal fun validatePendingVisualSeal(pendingPath: Path, resultPath: Path, pair: CandidatePair): com.fasterxml.jackson.databind.JsonNode {
    val pending = mapper.readTree(pendingPath.toFile())
    val result = mapper.readTree(resultPath.toFile())
    require(pending.path("schema").asText() == "bc.fresh_pending_visual.v1" && pending.path("status").asText() == "awaiting-visual" &&
        pending.path("run_id").asText().isNotBlank() && pending.path("run_id") == result.path("run_id") &&
        pending.path("candidates") == mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(pair.document()) &&
        result.path("status").asText() == "blocked" && result.path("blocker_code").asText() == "visual-review-required" &&
        result.path("pending_sha256").asText() == Hashes.sha256(pendingPath)) { "only an immutable successful-runtime seal blocked SOLELY on visual review can be finalized" }
    require(pending.path("proofs").isArray && !pending.path("proofs").isEmpty) { "pending visual seal lacks bound source/runtime/inventory proofs" }
    pending.path("proofs").forEach { requireSnapshot(mapper.treeToValue(it, FreshInputSnapshot::class.java)) }
    requireStableCandidates(pair)
    return pending
}

private fun validateStandaloneVisualTier(root: Path, marker: Path, reviewPath: Path) {
    requireReleaseMutex(root)
    val (pair, packageMarker) = validateVisualPackageBinding(root, marker)
    val runId = packageMarker.path("run_id").asText()
    val evidence = root.resolve("generated/test-evidence/$runId/release").toAbsolutePath().normalize()
    val forbiddenWorlds = listOf("smoke", "overworld-tele-soak", "tele-soak").mapNotNull { tier ->
        val events = evidence.parent.resolve("$tier/events.jsonl")
        if (!Files.isRegularFile(events)) null else Files.readAllLines(events).mapNotNull { line ->
            runCatching { mapper.readTree(line) }.getOrNull()
        }.firstOrNull { it.path("type").asText() == "validated" }?.path("world_save")?.asText()?.takeIf { it.isNotBlank() }?.let {
            Path.of(it).toAbsolutePath().normalize().parent.toString()
        }
    }.toSet()
    val attempts = evidence.parent.resolve("visual/attempts").also { it.createDirectories() }
    var worldClaim = runCatching { attemptedVisualWorld(reviewPath, pair) }.getOrNull()
    try {
        val provenance = readBoundVisualProvenance(evidence.resolve("provenance.json"),
            packageMarker.path("proofs_sha256").path("provenance.json").asText())
        val producerId = provenance.path("producer_id").textValue()
        val accepted = validateVisualReview(reviewPath, runId, pair, Instant.parse(packageMarker.path("created_at").asText()),
            forbiddenWorlds, producerId)
        worldClaim = accepted.worldClaim()
        requireUnusedVisualWorld(attempts, accepted.sessionId, Path.of(accepted.world), accepted.ownershipId)
        accepted.bindings.forEach(::requireSnapshot)
        requireStableCandidates(pair)
        val receipt = evidence.parent.resolve("visual/receipt.json")
        writeNewJson(receipt, mapOf("schema" to "bc.visual_tier.v1", "status" to "passed", "run_id" to runId,
            "candidates" to pair.document(), "package_ready" to fileSnapshot(marker),
            "producer_id" to producerId, "reviewer_id" to accepted.reviewerId,
            "review" to accepted.bindings.first(), "bindings" to accepted.bindings +
                fileSnapshot(recordVisualAttempt(attempts, reviewPath, "validated", worldClaim))))
        println("independent visual tier passed (release markers unchanged): $receipt")
    } catch (error: Exception) {
        runCatching { recordVisualAttempt(attempts, reviewPath, "failed", worldClaim) }.exceptionOrNull()?.let(error::addSuppressed)
        throw error
    }
}

internal fun validateVisualPackageBinding(root: Path, marker: Path): Pair<CandidatePair, com.fasterxml.jackson.databind.JsonNode> {
    val packageMarker = mapper.readTree(marker.toFile())
    val runId = packageMarker.path("run_id").asText()
    require(runId.matches(Regex("[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")) &&
        packageMarker.path("schema").asText() == "bc.package_ready.v1" &&
        packageMarker.path("status").asText() == "packaged") { "visual tier requires a real package-ready candidate" }
    val evidence = root.resolve("generated/test-evidence/$runId/release").toAbsolutePath().normalize()
    val candidate = packageMarker.path("candidates")
    val pair = CandidateLocator.locate(Path.of(candidate.path("client").asText()), Path.of(candidate.path("server").asText()))
    require(marker.toRealPath() == pair.release.resolve("package-ready.json").toRealPath() &&
        candidate == mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(pair.document())) { "visual tier candidate bytes changed" }
    val proofs = packageMarker.path("proofs_sha256")
    val provenance = evidence.resolve("provenance.json")
    val inventory = evidence.resolve("archive-members.json")
    require(proofs.path("provenance.json").asText() == Hashes.sha256(provenance) &&
        proofs.path("archive-members.json").asText() == Hashes.sha256(inventory) &&
        mapper.readTree(provenance.toFile()).path("candidates") == candidate &&
        mapper.readTree(inventory.toFile()).path("candidates") == candidate) { "visual tier packaging/source proofs are stale" }
    return pair to packageMarker
}

internal fun legacyVisualMemberHashes(schema: String, runtimeInputs: String, sources: List<QualifiedFreshSource>,
                                      mods: List<ActiveMod>): Map<String, String> {
    require(schema == "bc.fresh_dist_provenance.v3" && runtimeInputs == "48-fresh-sources-plus-accepted-build1-wlm") {
        "historical visual finalization only accepts the recognized frozen World Management provenance"
    }
    val byRepository = mods.associateBy { it.repository }
    val wlm = byRepository[FROZEN_WLM_REPOSITORY]
    require(wlm?.artifact == FROZEN_WLM_ARTIFACT && sources.size == 48 && mods.size == byRepository.size &&
        mods.map { it.artifact }.toSet().size == mods.size && sources.none { it.repository == FROZEN_WLM_REPOSITORY } && sources.size == sources.map { it.repository }.toSet().size &&
        sources.map { it.repository }.toSet() == byRepository.keys - FROZEN_WLM_REPOSITORY) {
        "historical plan must exclude the frozen World Management target and bind every other artifact exactly once"
    }
    return sources.associate { byRepository.getValue(it.repository).artifact to it.rawSha256 } + (FROZEN_WLM_ARTIFACT to FROZEN_WLM_SHA256)
}

private fun finalizeVisualRelease(root: Path, pendingPath: Path, reviewPath: Path) {
    requireFreshRuntimeAuthorization(System.getenv())
    requireReleaseMutex(root)
    val pending = mapper.readTree(pendingPath.toFile())
    val runId = pending.path("run_id").asText()
    require(runId.matches(Regex("[A-Za-z0-9][A-Za-z0-9_.-]{0,127}")))
    val evidence = root.resolve("generated/test-evidence/$runId/release").toAbsolutePath().normalize()
    require(pendingPath.toRealPath() == evidence.resolve("pending-visual.json").toRealPath() &&
        pending.path("schema").asText() == "bc.fresh_pending_visual.v1" && pending.path("status").asText() == "awaiting-visual") { "no valid successful-runtime visual-pending seal" }
    val result = mapper.readTree(evidence.resolve("fresh-release-result.json").toFile())
    require(result.path("status").asText() == "blocked" && result.path("blocker_code").asText() == "visual-review-required" &&
        result.path("pending_sha256").asText() == Hashes.sha256(pendingPath)) { "failed runtime/release cannot be promoted" }
    val candidate = pending.path("candidates")
    val pair = CandidateLocator.locate(Path.of(candidate.path("client").asText()), Path.of(candidate.path("server").asText()))
    require(candidate == mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(pair.document())) { "candidate bytes changed after runtime" }
    validatePendingVisualSeal(pendingPath, evidence.resolve("fresh-release-result.json"), pair)
    val proofs = pending.path("proofs").map { mapper.treeToValue(it, FreshInputSnapshot::class.java) }
    require(proofs.isNotEmpty()); proofs.forEach(::requireSnapshot)
    validateWorkspacePreservation(evidence.resolve("pre-mutation-backup/receipt.json"))
    val provenancePath = evidence.resolve("provenance.json")
    val provenanceProof = proofs.singleOrNull { it.kind == "file" && Path.of(it.path).toAbsolutePath().normalize() == provenancePath }
        ?: error("pending visual seal lacks the exact packaging provenance")
    val provenance = readBoundVisualProvenance(provenancePath, provenanceProof.sha256)
    val producerId = provenance.path("producer_id").textValue()
    val plan = mapper.treeToValue(provenance.path("plan"), FreshSourcePlan::class.java)
    val mods = provenance.path("mods").map { mapper.treeToValue(it.path("definition"), ActiveMod::class.java) }
    val expectedMembers = legacyVisualMemberHashes(provenance.path("schema").asText(),
        provenance.path("runtime_inputs").asText(), plan.sources, mods)
    val inventory = mapper.readTree(evidence.resolve("archive-members.json").toFile())
    val current = validatePackagedInventory(root, pair, mods)
    require(inventory.path("members") == mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(current)) { "full ZIP member inventory changed" }
    val currentClient = validateMaterializedClientBytes(root, runId, pair, mods)
    require(mapper.readTree(evidence.resolve("client-binary-inventory.json").toFile()) == mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(currentClient)) { "materialized client byte inventory changed since Smoke" }
    requireRawCustomMembers(current, expectedMembers)
    val start = Instant.parse(pending.path("runtime_started_at").asText())
    validateSmokeEvidence(evidence.parent.resolve("smoke/run.json"), runId, pair, start)
    validateTeleSoakReceipt(evidence.parent.resolve("tele-soak/run.json"), runId, pair, start)
    val attempts = evidence.resolve("visual-finalizations").also { it.createDirectories() }
    val pendingSnapshot = fileSnapshot(pendingPath)
    val resultSnapshot = fileSnapshot(evidence.resolve("fresh-release-result.json"))
    var worldClaim = runCatching { attemptedVisualWorld(reviewPath, pair) }.getOrNull()
    try {
        val accepted = validateVisualReview(reviewPath, runId, pair, Instant.parse(pending.path("created_at").asText()),
            pending.path("runtime_worlds").map { it.asText() }.toSet(), producerId)
        worldClaim = accepted.worldClaim()
        requireUnusedVisualWorld(attempts, accepted.sessionId, Path.of(accepted.world), accepted.ownershipId)
        val allProofs = proofs + accepted.bindings + pendingSnapshot + resultSnapshot
        allProofs.forEach(::requireSnapshot); requireStableCandidates(pair)
        val attempt = recordVisualAttempt(attempts, reviewPath, "validated", worldClaim)
        writeNewJson(pair.release.resolve("ready.json"), mapOf("schema" to "bc.release_ready.v3", "run_id" to runId, "status" to "passed",
            "created_at" to Instant.now().toString(), "candidates" to pair.document(), "required_gates" to listOf("smoke", "tele-soak", "in-world-visual"),
            "producer_id" to producerId, "reviewer_id" to accepted.reviewerId,
            "pending" to pendingSnapshot, "visual_review" to accepted.bindings.first(), "proofs" to allProofs + fileSnapshot(attempt),
            "fresh_source_count" to plan.sources.size, "frozen_wlm_sha256" to FROZEN_WLM_SHA256, "frozen_supervisor_sha256" to FROZEN_SUPERVISOR_SHA256))
        println("fresh release ready after real in-world visual acceptance: ${pair.release.resolve("ready.json")}")
    } catch (error: Exception) {
        runCatching { recordVisualAttempt(attempts, reviewPath, "failed", worldClaim) }.exceptionOrNull()?.let(error::addSuppressed)
        throw error
    }
}

private fun capture(cwd: Path, command: List<String>): String {
    val process = ProcessBuilder(command).directory(cwd.toFile()).redirectErrorStream(true).start()
    val output = process.inputStream.bufferedReader().use { it.readText() }
    require(process.waitFor() == 0) { "command failed: ${command.joinToString(" ")}" }
    return output
}
