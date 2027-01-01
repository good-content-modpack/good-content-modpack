#!/usr/bin/env kotlin

import kotlin.system.exitProcess

// Kotlin's script cache can retain __FILE__ from a byte-identical copied checkout.
// The real runner argv ends with the invocation path followed by the script arguments.
val invocation = ProcessHandle.current().info().arguments().orElse(emptyArray()).dropLast(args.size).lastOrNull()
val root = System.getenv("BC_PACK_TEST_ROOT")?.let { java.io.File(it).canonicalFile }
    ?: invocation?.let { java.io.File(it) }?.takeIf { it.name == "test.main.kts" && it.isFile }?.canonicalFile?.parentFile
    ?: error("Run the checkout's test.main.kts directly or set BC_PACK_TEST_ROOT")
require(root.resolve("test.main.kts").isFile && root.resolve("pack-test-lock.main.kts").isFile && root.resolve("gradlew").isFile) {
    "Not a pack-test checkout: $root"
}

val stressUsage = "./test.main.kts start-stop-stress --server ZIP [--world same|fresh] [--minutes N] [--timeout-minutes N]"
if (args.firstOrNull() == "start-stop-stress") {
    val keys = mapOf("--server" to "stressServer", "--world" to "stressWorld", "--minutes" to "stressMinutes",
        "--timeout-minutes" to "stressTimeout")
    val options = args.drop(1).chunked(2)
    require(options.all { it.size == 2 && it[0] in keys } && options.distinctBy { it[0] }.size == options.size &&
        options.any { it[0] == "--server" }) { "usage: $stressUsage" }
    val command = listOf(root.resolve("gradlew").absolutePath, "--no-daemon", "--max-workers=2", "startStopStress") +
        options.map { (k, v) -> "-P${keys.getValue(k)}=${if (k == "--server") java.io.File(v).canonicalPath else v}" }
    exitProcess(ProcessBuilder(listOf(root.resolve("pack-test-lock.main.kts").absolutePath, "run", "test", "start-stop-stress", "--") + command)
        .directory(root).inheritIO().start().waitFor())
}

fun usage(): Nothing {
    System.err.println("usage: ./test.main.kts industrial-heat [--client ZIP --server ZIP]\n       ./test.main.kts emi-pages [--client ZIP --server ZIP]\n       ./test.main.kts dimension-fonts [--client ZIP --server ZIP]\n       ./test.main.kts smoke [--client ZIP --server ZIP] [--diagnose-from FAILED_RUN_JSON]\n       ./test.main.kts overworld-tele-soak [--client ZIP --server ZIP]\n       ./test.main.kts tele-soak [--client ZIP --server ZIP] [--diagnose-from FAILED_RUN_JSON]\n       Optional standalone terrain diagnostic (except industrial-heat or replay): --stress-seed random|N\n       $stressUsage")
    exitProcess(2)
}
val tier = args.firstOrNull()?.takeIf { it in setOf("smoke", "overworld-tele-soak", "tele-soak", "dimension-fonts", "emi-pages", "industrial-heat") } ?: usage()
val options = linkedMapOf<String, String>()
var index = 1
while (index < args.size) {
    val option = args[index]
    if (option !in setOf("--client", "--server", "--diagnose-from", "--stress-seed") || option in options || index + 1 >= args.size) usage()
    options[option] = args[index + 1]
    index += 2
}
if (("--client" in options) != ("--server" in options)) usage()
if (tier !in setOf("smoke", "tele-soak") && "--diagnose-from" in options) usage()
if (options.values.any { it.isBlank() }) usage()
// Standing full-pack EULA/world approval is recorded in AGENTS.md; no per-run grant is needed.
val command = mutableListOf(root.resolve("gradlew").absolutePath, "--no-daemon", "--max-workers=2",
    "-Pkotlin.compiler.execution.strategy=in-process", "packSession",
    "-PsessionTier=$tier", "-PsessionMinutes=0")
options["--client"]?.let { command += "-PsessionClient=${java.io.File(it).canonicalPath}" }
options["--server"]?.let { command += "-PsessionServer=${java.io.File(it).canonicalPath}" }
options["--diagnose-from"]?.let { command += "-PsessionDiagnoseFrom=${java.io.File(it).canonicalPath}" }
// The lock wrapper validates inherited tokens as well as acquiring fresh locks.
val runner = ProcessBuilder(listOf(root.resolve("pack-test-lock.main.kts").absolutePath, "run", "test", tier, "--") + command)
// Never inherit a diagnostic terrain override into a normal or release invocation.
runner.environment().remove("GC_SESSION_STRESS_SEED")
options["--stress-seed"]?.let { seed ->
    runner.environment()["GC_SESSION_STRESS_SEED"] = when (seed) {
        "random" -> kotlin.random.Random.nextLong().toString()
        else -> seed.toLongOrNull()?.toString() ?: usage()
    }
}
exitProcess(runner.directory(root).inheritIO().start().waitFor())
