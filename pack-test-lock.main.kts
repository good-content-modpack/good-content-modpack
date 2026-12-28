#!/usr/bin/env kotlin

import java.nio.channels.FileChannel
import java.nio.channels.OverlappingFileLockException
import java.nio.charset.StandardCharsets
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS
import java.nio.file.NoSuchFileException
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.nio.file.StandardOpenOption
import java.time.Instant
import java.util.UUID
import java.util.concurrent.TimeUnit
import kotlin.system.exitProcess

fun usage(): Nothing {
    System.err.println("usage: ./pack-test-lock.main.kts run <kind> <selector> -- <command> [args...] | verify [release]")
    exitProcess(2)
}

fun json(value: String?): String = buildString {
    for (char in value.orEmpty()) when (char) {
        '\\' -> append("\\\\")
        '"' -> append("\\\"")
        '\n' -> append("\\n")
        '\r' -> append("\\r")
        '\t' -> append("\\t")
        '\b' -> append("\\b")
        '\u000c' -> append("\\f")
        in '\u0000'..'\u001f' -> append("\\u").append(char.code.toString(16).padStart(4, '0'))
        else -> append(char)
    }
}

data class OwnerIdentity(val token: String, val pid: Long, val started: Instant, val kind: String, val selector: String?)

fun readOwnerBytes(owner: Path): String = Files.newInputStream(owner, StandardOpenOption.READ, NOFOLLOW_LINKS)
    .bufferedReader(StandardCharsets.UTF_8).use { it.readText() }

fun readOwner(owner: Path, read: (Path) -> String = ::readOwnerBytes): OwnerIdentity? {
    if (!Files.isRegularFile(owner, NOFOLLOW_LINKS)) return null
    val value = try { read(owner) } catch (_: NoSuchFileException) { return null }
    fun field(name: String) = Regex("\"$name\"\\s*:\\s*\"([^\"]+)\"").find(value)?.groupValues?.get(1)
    if (field("schema") != "bc.pack_test_owner.v1") return null
    val token = field("token") ?: return null
    val pid = Regex("\"pid\"\\s*:\\s*(\\d+)").find(value)?.groupValues?.get(1)?.toLongOrNull() ?: return null
    val started = field("process_started_at")?.let { runCatching { Instant.parse(it) }.getOrNull() } ?: return null
    val kind = field("kind") ?: return null
    return OwnerIdentity(token, pid, started, kind, field("selector"))
}

fun safeReleaseSelector(owner: OwnerIdentity): String? {
    if (owner.kind != "release") return null
    val selector = owner.selector ?: return null
    if (selector in setOf("package-only", "visual-tier", "finalize-visual")) return selector
    val tiers = selector.split(',')
    return selector.takeIf { tiers == listOf("smoke", "overworld-tele-soak", "tele-soak").filter { tier -> tier in tiers } }
}

fun ownerIsAncestor(owner: OwnerIdentity): Boolean {
    var ancestor = ProcessHandle.current().parent().orElse(null)
    while (ancestor != null) {
        if (ancestor.pid() == owner.pid) return ancestor.isAlive && ancestor.info().startInstant().orElse(null) == owner.started
        ancestor = ancestor.parent().orElse(null)
    }
    return false
}

fun writeAtomic(target: Path, content: String) {
    val temporary = target.resolveSibling(".${target.fileName}.${ProcessHandle.current().pid()}.tmp")
    Files.writeString(temporary, content, StandardCharsets.UTF_8, StandardOpenOption.CREATE_NEW)
    try {
        Files.move(temporary, target, StandardCopyOption.REPLACE_EXISTING, StandardCopyOption.ATOMIC_MOVE)
    } catch (_: java.nio.file.AtomicMoveNotSupportedException) {
        Files.move(temporary, target, StandardCopyOption.REPLACE_EXISTING)
    }
}

val stateRoot = System.getenv("BC_PACK_TEST_STATE_ROOT")?.takeIf(String::isNotBlank)?.let(Path::of)
    ?: Path.of(System.getProperty("user.home"), ".local/share/worklane/pack-tests")
val lockPath = stateRoot.toAbsolutePath().normalize().resolve("runner.lock")
val ownerPath = lockPath.resolveSibling("owner.json")
val inherited = System.getenv("BC_PACK_TEST_LOCK_TOKEN")?.takeIf(String::isNotBlank)

fun verifiedInheritance(expectedKind: String?): Boolean {
    if (inherited == null || System.getenv("BC_PACK_TEST_LOCK_OWNER") != ownerPath.toString()) return false
    return runCatching {
        val before = readOwner(ownerPath) ?: return false
        if (before.token != inherited || (expectedKind != null && before.kind != expectedKind) || !ownerIsAncestor(before)) return false
        if (!Files.isRegularFile(lockPath, NOFOLLOW_LINKS)) return false
        FileChannel.open(lockPath, StandardOpenOption.WRITE, NOFOLLOW_LINKS).use { channel ->
            // A record lock, not the presence of runner.lock or stale owner.json,
            // is what fences other fixture writers.
            channel.tryLock()?.use { return false }
            val after = readOwner(ownerPath)
            after == before && ownerIsAncestor(before)
        }
    }.getOrDefault(false)
}

fun refuseInheritance(): Nothing {
    System.err.println("pack-test lock has no matching live owner with a contended record lock: $ownerPath")
    exitProcess(75)
}

if (args.firstOrNull() == "verify") {
    if (args.size > 2 || (args.size == 2 && args[1] != "release")) usage()
    if (!verifiedInheritance(args.getOrNull(1))) refuseInheritance()
    exitProcess(0)
}
if (args.size < 5 || args[0] != "run" || args[3] != "--") usage()
val kind = args[1]
val selector = args[2]
val command = args.drop(4)
if (kind !in setOf("test", "release") || command.isEmpty()) usage()

fun runChild(token: String, releaseOwnership: () -> Unit = {}): Int {
    val invocation = ProcessHandle.current().info().arguments().orElse(emptyArray()).dropLast(args.size).lastOrNull()
    val script = invocation?.let { Path.of(it) }?.takeIf { it.fileName.toString() == "pack-test-lock.main.kts" }
        ?: error("invoke pack-test-lock.main.kts directly")
    val supervisor = script.toRealPath().resolveSibling("scripts/pack_test_children.py")
    require(Files.isRegularFile(supervisor, NOFOLLOW_LINKS)) { "missing workload supervisor: $supervisor" }
    val builder = ProcessBuilder(listOf("python3", "-B", supervisor.toString()) + command).inheritIO()
    builder.environment()["BC_PACK_TEST_LOCK_TOKEN"] = token
    builder.environment()["BC_PACK_TEST_LOCK_OWNER"] = ownerPath.toString()
    builder.environment()["BC_PACK_TEST_STATE_ROOT"] = lockPath.parent.toString()

    val monitor = Any()
    var child: Process? = null
    var closing = false
    fun drain() = synchronized(monitor) {
        if (closing) return@synchronized
        closing = true
        var interrupted = Thread.interrupted()
        try {
            child?.let { supervisorProcess ->
                if (supervisorProcess.isAlive) supervisorProcess.destroy()
                // The Linux subreaper exits only after its workload is stopped
                // and reaped. Do not release the record lock on an arbitrary
                // wrapper timeout while a fixture can still write.
                while (supervisorProcess.isAlive) {
                    try { supervisorProcess.waitFor(1, TimeUnit.SECONDS) }
                    catch (_: InterruptedException) { interrupted = true }
                }
            }
            releaseOwnership()
        } finally {
            if (interrupted) Thread.currentThread().interrupt()
        }
    }
    val runtime = Runtime.getRuntime()
    val hook = Thread(::drain, "pack-test-lock-cleanup")
    runtime.addShutdownHook(hook)
    try {
        val process = synchronized(monitor) {
            check(!closing) { "pack-test shutdown preceded workload start" }
            builder.start().also { child = it }
        }
        return process.waitFor()
    } finally {
        drain()
        runCatching { runtime.removeShutdownHook(hook) }
    }
}

if (inherited != null) {
    if (!verifiedInheritance(kind.takeIf { it == "release" })) refuseInheritance()
    exitProcess(runChild(inherited))
}

Files.createDirectories(lockPath.parent)
val channel = FileChannel.open(lockPath, StandardOpenOption.CREATE, StandardOpenOption.WRITE, NOFOLLOW_LINKS)
val lock = try {
    if (System.getenv("GC_PT_QUEUE") == "1") channel.lock() else channel.tryLock()
} catch (_: OverlappingFileLockException) {
    null
}
val heldLock = lock ?: run {
    val identity = runCatching { readOwner(ownerPath) }.getOrNull()?.takeIf { it.kind in setOf("test", "release") }
    val summary = identity?.let { owner ->
        "pid=${owner.pid} kind=${owner.kind} process_started_at=${owner.started}" +
            (safeReleaseSelector(owner)?.let { " selector=$it" } ?: "")
    } ?: "owner metadata unavailable"
    System.err.println("pack-test runner is busy: $summary")
    channel.close()
    exitProcess(75)
}

val token = UUID.randomUUID().toString()
val process = ProcessHandle.current()
val pid = process.pid()
val processStarted = process.info().startInstant().orElseThrow { IllegalStateException("lock owner lacks a process start identity") }
val owner = """{
  "schema": "bc.pack_test_owner.v1",
  "token": "${json(token)}",
  "pid": $pid,
  "process_started_at": "$processStarted",
  "started_at": "${Instant.now()}",
  "kind": "${json(kind)}",
  "selector": "${json(selector)}",
  "agent": "${json(System.getenv("HERDR_AGENT_NAME") ?: System.getenv("CODEX_AGENT_NAME"))}",
  "herdr_session": "${json(System.getenv("HERDR_SESSION"))}",
  "herdr_pane_id": "${json(System.getenv("HERDR_PANE_ID"))}",
  "handoff": "${json(System.getenv("BC_PACK_TEST_HANDOFF"))}",
  "client_sha256": "${json(System.getenv("BC_TEST_CLIENT_SHA256"))}",
  "server_sha256": "${json(System.getenv("BC_TEST_SERVER_SHA256"))}",
  "command": "${json(command.joinToString(" "))}"
}
"""
writeAtomic(ownerPath, owner)

val cleanupMonitor = Any()
var cleaned = false
fun cleanup() = synchronized(cleanupMonitor) {
    if (cleaned) return@synchronized
    cleaned = true
    runCatching {
        if (readOwner(ownerPath)?.token == token) Files.deleteIfExists(ownerPath)
    }
    runCatching { heldLock.release() }
    runCatching { channel.close() }
    Unit
}
val status = try {
    runChild(token, ::cleanup)
} finally {
    cleanup()
}
exitProcess(status)
