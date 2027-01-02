#!/usr/bin/env kotlin

import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import kotlin.system.exitProcess

// Resolve the invocation, not the Kotlin compilation cache's __FILE__.
val invocation = ProcessHandle.current().info().arguments().orElse(emptyArray()).dropLast(args.size).lastOrNull()
val root = System.getenv("GC_PT_RELEASE_ROOT")?.let { java.io.File(it).canonicalFile }
    ?: invocation?.let { java.io.File(it) }?.takeIf { it.name == "release.main.kts" && it.isFile }?.canonicalFile?.parentFile
    ?: error("Run the checkout's release.main.kts directly or set GC_PT_RELEASE_ROOT")
require(root.resolve("release.main.kts").isFile && root.resolve("pack-test-lock.main.kts").isFile) { "Not a release checkout: $root" }
if (args.isEmpty()) {
    println("Usage: ./release.main.kts COMMAND [options]\n  plan --brief | build | test --force-test | retry | status --brief | stop --attempt ID\n  --help for details. No operation started.")
    exitProcess(0)
}
val internalDispatch = args.firstOrNull() == "--lock-dispatch"
val request = if (internalDispatch) args.drop(1) else args.toList()
val normalized = request.toMutableList()
if (!internalDispatch && args.firstOrNull() in setOf("--help", "-h", "build", "test", "release", "resume", "recover", "review", "full", "diff", "retry", "status", "stop", "storage", "failures", "verify-changes")) {
    exitProcess(ProcessBuilder(listOf("python3", "-B", root.resolve("scripts/pt_release.py").path) + args)
        .directory(root).inheritIO().start().waitFor())
}
if (args.firstOrNull() == "plan") {
    exitProcess(ProcessBuilder(listOf("python3", "-B", root.resolve("scripts/pt_plan.py").path) + args.drop(1))
        .directory(root).inheritIO().start().waitFor())
}
val usage = "usage: ./release.main.kts [--jobs 1..4] [--runtime-tiers none|smoke|smoke,overworld-tele-soak|smoke,tele-soak|...] [--use-bundled-mods]\n       ./release.main.kts [--jobs 1..4] --fresh-source-plan FILE [--runtime-tiers none|smoke|...]\n       ./release.main.kts --visual-tier PACKAGE_READY_JSON --visual-review REVIEW_JSON\n       ./release.main.kts --finalize-visual PENDING_JSON --visual-review REVIEW_JSON"
var jobs = 2
var runtimeTiers = "none"
var useBundledMods = false
var freshSourcePlan: String? = null
var pendingVisual: String? = null
var visualPackage: String? = null
var visualReview: String? = null
val seen = mutableSetOf<String>()
var index = 0
while (index < request.size) {
    val option = request[index]
    if (option !in setOf("--jobs", "--runtime-tiers", "--use-bundled-mods", "--fresh-source-plan", "--finalize-visual", "--visual-tier", "--visual-review") || !seen.add(option)) {
        System.err.println(usage)
        exitProcess(2)
    }
    if (option in setOf("--fresh-source-plan", "--finalize-visual", "--visual-tier", "--visual-review", "--runtime-tiers")) {
        val value = request.getOrNull(index + 1)
        if (value.isNullOrBlank() || value.startsWith("--")) {
            System.err.println(usage)
            exitProcess(2)
        }
        if (option == "--runtime-tiers") runtimeTiers = value else {
            val path = java.io.File(value).canonicalPath
            normalized[index + 1] = path
            when (option) {
                "--fresh-source-plan" -> freshSourcePlan = path
                "--finalize-visual" -> pendingVisual = path
                "--visual-tier" -> visualPackage = path
                "--visual-review" -> visualReview = path
            }
        }
        index += 2
        continue
    }
    if (option == "--use-bundled-mods") {
        useBundledMods = true
        index++
        continue
    }
    val value = request.getOrNull(index + 1)?.toIntOrNull()
    if (value == null || (option == "--jobs" && value !in 1..4)) {
        System.err.println(usage)
        exitProcess(2)
    }
    jobs = value
    index += 2
}

if ((pendingVisual != null || visualPackage != null || visualReview != null) &&
    (visualReview == null || (pendingVisual == null) == (visualPackage == null) ||
        (pendingVisual != null && seen != setOf("--finalize-visual", "--visual-review")) ||
        (visualPackage != null && seen != setOf("--visual-tier", "--visual-review")))) {
    System.err.println("visual validation requires one candidate marker and one review, with no build/release flags\n$usage")
    exitProcess(2)
}

val selectedTiers = if (runtimeTiers == "none") emptyList() else runtimeTiers.split(',')
val allowedTiers = listOf("smoke", "overworld-tele-soak", "tele-soak")
if ((freshSourcePlan != null && useBundledMods) ||
    (runtimeTiers != "none" && (selectedTiers.distinct() != selectedTiers || selectedTiers != allowedTiers.filter { it in selectedTiers }))) {
    System.err.println("invalid release runtime tier selection or incompatible bundled fresh-source inputs\n$usage")
    exitProcess(2)
}

val mutex = root.resolve("pack-test-lock.main.kts").absolutePath
if (!internalDispatch) {
    val selector = when {
        visualPackage != null -> "visual-tier"
        pendingVisual != null -> "finalize-visual"
        selectedTiers.isEmpty() -> "package-only"
        else -> selectedTiers.joinToString(",")
    }
    val command = listOf(mutex, "run", "release", selector, "--", root.resolve("release.main.kts").absolutePath,
        "--lock-dispatch") + normalized
    exitProcess(ProcessBuilder(command).directory(root).inheritIO().start().waitFor())
}
val admission = ProcessBuilder(mutex, "verify", "release").directory(root).inheritIO().start().waitFor()
if (admission != 0) exitProcess(admission)

// Visual validation is separate from packaging and never starts a world or rewrites release markers.
if (visualPackage != null) {
    exitProcess(ProcessBuilder(root.resolve("gradlew").absolutePath, "--no-daemon", "validateFreshVisualTier",
        "-PreleaseVisualPackage=$visualPackage", "-PreleaseVisualReview=$visualReview")
        .directory(root).inheritIO().start().waitFor())
}
// Retained historical pending-visual receipts remain finalizable under their original contract.
if (pendingVisual != null) {
    exitProcess(ProcessBuilder(root.resolve("gradlew").absolutePath, "--no-daemon", "finalizeFreshDist",
        "-PreleaseVisualPending=$pendingVisual", "-PreleaseVisualReview=$visualReview")
        .directory(root).inheritIO().start().waitFor())
}

// A release always owns a fresh identity; stale successful evidence cannot authorize it.
val runId = DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss'Z'").withZone(ZoneOffset.UTC)
    .format(Instant.now()) + "-" + ProcessHandle.current().pid()
val evidence = root.resolve("generated/test-evidence/$runId")
check(evidence.parentFile.mkdirs() || evidence.parentFile.isDirectory) { "cannot create evidence root" }
check(evidence.mkdir()) { "release evidence already exists or cannot be created: $evidence" }
evidence.resolve("release-request.txt").writeText(
    "run_id=$runId\njobs=$jobs\nruntime_tiers=$runtimeTiers\nuse_bundled_mods=$useBundledMods\nfresh_source_plan=${freshSourcePlan ?: ""}\nstarted_at=${Instant.now()}\n")
// Keep the pack compiler inside the process tree owned by the release lock.
val command = mutableListOf(root.resolve("gradlew").absolutePath, "--no-daemon",
    "-Pkotlin.compiler.execution.strategy=in-process", "prepareFreshDist",
    "-PreleaseJobs=$jobs", "-PreleaseSoakMinutes=0", "-PreleaseRuntimeTiers=$runtimeTiers", "-PreleaseUseBundledMods=$useBundledMods")
freshSourcePlan?.let { command += "-PreleaseFreshSourcePlan=$it" }
val status = ProcessBuilder(command)
    .directory(root).inheritIO().apply { environment()["BC_TEST_RUN_ID"] = runId }.start().waitFor()
println("release run: $runId")
println("evidence: ${evidence.absolutePath}")
exitProcess(status)
