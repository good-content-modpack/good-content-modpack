package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.io.BufferedWriter
import java.net.ServerSocket
import java.nio.file.FileAlreadyExistsException
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS
import java.nio.file.Path
import java.nio.file.StandardCopyOption
import java.nio.file.StandardOpenOption
import java.nio.file.attribute.PosixFilePermissions
import java.security.MessageDigest
import java.time.Duration
import java.time.Instant
import java.util.concurrent.TimeUnit
import java.util.zip.ZipEntry
import java.util.zip.ZipFile
import kotlin.io.path.createDirectories
import kotlin.io.path.exists
import kotlin.io.path.isDirectory
import kotlin.io.path.readText

/** The two immutable inputs to a session. Preparing a session never builds these. */
data class CandidatePair(
    val release: Path,
    val client: Path,
    val server: Path,
    val clientSha256: String,
    val serverSha256: String,
) {
    fun assertUnchanged() {
        check(Hashes.sha256(client) == clientSha256) { "client candidate changed: $client" }
        check(Hashes.sha256(server) == serverSha256) { "server candidate changed: $server" }
    }
    fun document(): Map<String, String> = linkedMapOf(
        "client" to client.toString(), "server" to server.toString(),
        "client_sha256" to clientSha256, "server_sha256" to serverSha256,
    )
}

object Hashes {
    fun sha256(bytes: ByteArray): String = java.util.HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes))

    fun sha256(path: Path): String {
        val digest = MessageDigest.getInstance("SHA-256")
        Files.newInputStream(path).use { input ->
            val buffer = ByteArray(1024 * 1024)
            while (true) {
                val count = input.read(buffer)
                if (count < 0) break
                digest.update(buffer, 0, count)
            }
        }
        return digest.digest().joinToString("") { "%02x".format(it) }
    }
}

object CandidateLocator {
    fun locate(root: Path): CandidatePair {
        val dist = root.resolve("dist")
        require(dist.isDirectory()) { "dist/ is absent; supply --client ZIP --server ZIP or explicitly prepare a distribution" }
        fun candidates(side: String) = Files.walk(dist).use { stream ->
            stream.filter { Files.isRegularFile(it) && it.endsWith("$side/good-content.zip") }.sorted().toList()
        }
        val clients = candidates("client")
        val servers = candidates("server")
        require(clients.size == 1 && servers.size == 1) {
            "dist/ must contain exactly one ZIP pair (found ${clients.size}/${servers.size}); supply explicit paths"
        }
        require(clients.single().parent.parent == servers.single().parent.parent) { "candidate ZIPs belong to different releases" }
        return locate(clients.single(), servers.single())
    }

    fun locate(client: Path, server: Path): CandidatePair {
        val c = client.toRealPath()
        val s = server.toRealPath()
        require(Files.isRegularFile(c) && Files.isRegularFile(s) && !Files.isSameFile(c, s)) { "two distinct packaged ZIP files are required" }
        // Canonical release layout uses sibling client/ and server/ directories.
        // Explicit standalone inputs need not follow it; use the client's parent
        // for their informational release field rather than assuming a grandparent.
        val release = if (c.endsWith("client/good-content.zip") && s.endsWith("server/good-content.zip") &&
            c.parent.parent == s.parent.parent) c.parent.parent else c.parent
        return CandidatePair(requireNotNull(release), c, s, Hashes.sha256(c), Hashes.sha256(s))
    }
}

internal object ZipContracts {
    internal data class Limits(val entries: Int = 100_000, val memberBytes: Long = 2L * 1024 * 1024 * 1024,
                               val totalBytes: Long = 12L * 1024 * 1024 * 1024) {
        init { require(entries > 0 && memberBytes > 0 && totalBytes > 0) }
    }

    private data class Member(val entry: ZipEntry, val parts: List<String>)
    private data class Contents(val root: String, val members: List<Member>)

    private fun preflight(archive: ZipFile, limits: Limits): Contents {
        require(archive.size() in 1..limits.entries) { "server ZIP entry count exceeds its limit or is empty" }
        var total = 0L
        val seen = mutableSetOf<String>()
        val files = mutableSetOf<String>()
        val members = archive.entries().asSequence().map { entry ->
            val name = entry.name.removeSuffix("/")
            val parts = name.split('/')
            require(name.none { it == '\\' || it == ':' || it.isISOControl() } &&
                parts.none { it.isBlank() || it == "." || it == ".." } && (entry.isDirectory || parts.size >= 2) && seen.add(name)) {
                "unsafe, duplicate or root-level ZIP entry: ${entry.name}"
            }
            require(entry.size in 0..limits.memberBytes && (!entry.isDirectory || entry.size == 0L)) {
                "invalid or oversized ZIP entry: ${entry.name}"
            }
            require(entry.size <= limits.totalBytes - total) { "expanded ZIP exceeds total size limit" }
            total += entry.size
            if (!entry.isDirectory) files.add(name)
            Member(entry, parts)
        }.toList()
        val roots = members.map { it.parts.first() }.toSet()
        require(roots.size == 1 && files.isNotEmpty()) { "server ZIP must have one populated top-level directory" }
        members.forEach { member ->
            var parent = ""
            for (part in member.parts.dropLast(1)) {
                parent = if (parent.isEmpty()) part else "$parent/$part"
                require(parent !in files) { "ZIP file conflicts with ancestor directory: $parent" }
            }
        }
        return Contents(roots.single(), members)
    }

    internal fun copyMember(input: java.io.InputStream, output: java.io.OutputStream, declaredBytes: Long,
                            budget: Long, name: String, buffer: ByteArray): Long {
        var expanded = 0L
        val admitted = minOf(declaredBytes, budget)
        while (true) {
            val count = input.read(buffer)
            if (count < 0) break
            require(count <= admitted - expanded) { "ZIP expansion exceeds admitted size: $name" }
            expanded += count
            output.write(buffer, 0, count)
        }
        require(expanded == declaredBytes) { "truncated ZIP member: $name" }
        return expanded
    }

    fun extract(zip: Path, destination: Path, limits: Limits = Limits()): Path = ZipFile(zip.toFile()).use { archive ->
        val contents = preflight(archive, limits)
        val base = destination.toAbsolutePath().normalize()
        val parent = requireNotNull(base.parent) { "server ZIP destination must be below an existing directory" }
        require(Files.isDirectory(parent, NOFOLLOW_LINKS) && parent.toRealPath() == parent) {
            "server ZIP destination has a missing or linked ancestor: $parent"
        }
        val owned = linkedSetOf<Path>()
        val directories = mutableSetOf<Path>()
        fun createDirectory(path: Path) {
            if (path !in directories) {
                Files.createDirectory(path, PosixFilePermissions.asFileAttribute(PosixFilePermissions.fromString("rwx------")))
                owned.add(path)
                directories.add(path)
            }
            require(Files.isDirectory(path, NOFOLLOW_LINKS) && path.toRealPath() == path) { "ZIP extraction directory redirected: $path" }
        }
        try {
            createDirectory(base)
            var totalRemaining = limits.totalBytes
            val buffer = ByteArray(64 * 1024)
            for ((entry, parts) in contents.members) {
                var target = base
                for (part in parts.dropLast(if (entry.isDirectory) 0 else 1)) {
                    target = target.resolve(part)
                    createDirectory(target)
                }
                if (entry.isDirectory) continue
                target = target.resolve(parts.last())
                archive.getInputStream(entry).use { input ->
                    Files.newOutputStream(target, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE, NOFOLLOW_LINKS).use { output ->
                        owned.add(target)
                        totalRemaining -= copyMember(input, output, entry.size, minOf(totalRemaining, limits.memberBytes), entry.name, buffer)
                    }
                }
            }
            base.resolve(contents.root)
        } catch (failure: Throwable) {
            for (path in owned.toList().asReversed()) {
                try { Files.deleteIfExists(path) } catch (cleanup: Exception) { failure.addSuppressed(cleanup) }
            }
            throw failure
        }
    }
}

private fun createEvidenceDirectory(root: Path, directory: Path) {
    val base = root.toAbsolutePath().normalize()
    require(base.toRealPath() == base && Files.isDirectory(base, NOFOLLOW_LINKS)) { "evidence root must be a real directory: $base" }
    var parent = base
    for (part in base.relativize(directory.parent)) {
        parent = parent.resolve(part)
        try {
            Files.createDirectory(parent)
        } catch (_: FileAlreadyExistsException) {
            require(Files.isDirectory(parent, NOFOLLOW_LINKS)) { "linked or non-directory evidence ancestor: $parent" }
        }
    }
    require(parent.toRealPath() == parent) { "evidence parent redirected: $parent" }
    // Reusing an old run must never overwrite a previous pass or masquerade as fresh evidence.
    Files.createDirectory(directory)
    require(directory.toRealPath() == directory) { "evidence directory redirected: $directory" }
}

/** Events and a single terminal result; logs/worlds are never pruned by the runner. */
class SessionEvidence(val root: Path, val runId: String, val tier: String, val pair: CandidatePair,
    val diagnostic: Boolean = false, ownedDirectory: Path? = null,
    eventContext: Map<String, Any?> = emptyMap()) {
    private val mapper = jacksonObjectMapper()
    private val context = mapper.valueToTree<com.fasterxml.jackson.databind.node.ObjectNode>(eventContext)
    private val reserved = setOf("type", "time")
    private var closed = false
    private val runDirectory = root.resolve("generated/test-evidence/$runId").toAbsolutePath().normalize()
    val directory = (ownedDirectory ?: runDirectory.resolve("$tier${if (diagnostic) "-diagnostic" else ""}"))
        .toAbsolutePath().normalize().also {
            require(it != runDirectory && it.startsWith(runDirectory)) { "evidence must be a new directory under its own run" }
        }
    val fixture = directory.resolve("fixture")
    private val started = Instant.now()
    private val teleSoak = if (!diagnostic && tier in setOf(SessionTier.TELE_SOAK.selector,
            SessionTier.OVERWORLD_TELE_SOAK.selector))
        TeleSoakReceipt(overworldOnly = tier == SessionTier.OVERWORLD_TELE_SOAK.selector) else null

    init {
        require(runId.matches(Regex("[A-Za-z0-9][A-Za-z0-9_.-]{0,127}"))) { "unsafe run ID" }
        require(tier.matches(Regex("[A-Za-z0-9][A-Za-z0-9_-]{0,127}"))) { "unsafe evidence tier" }
        require(context.fieldNames().asSequence().none { it in reserved })
        createEvidenceDirectory(root, directory)
        Files.createDirectory(fixture)
        append("session_started", mapOf("tier" to tier, "candidates" to pair.document()))
        summary("running", null)
    }

    @Synchronized fun event(type: String, fields: Map<String, Any?> = emptyMap()) {
        check(!closed) { "session evidence is already closed" }
        require(type != "session_started" && type != "session_finished") { "session boundaries are owned by the evidence writer" }
        append(type, fields)
    }

    private fun append(type: String, fields: Map<String, Any?>) {
        val snapshot = fields.toMap()
        require(snapshot.keys.none { it in reserved || context.has(it) }) { "event cannot replace its header or immutable session context" }
        val event = mapper.createObjectNode().put("time", Instant.now().toString()).put("type", type)
        event.setAll<com.fasterxml.jackson.databind.node.ObjectNode>(context)
        event.setAll<com.fasterxml.jackson.databind.node.ObjectNode>(mapper.valueToTree<com.fasterxml.jackson.databind.node.ObjectNode>(snapshot))
        val line = mapper.writeValueAsString(event)
        try {
            teleSoak?.record(type, snapshot)
            Files.writeString(directory.resolve("events.jsonl"), "$line\n", StandardOpenOption.CREATE, StandardOpenOption.APPEND)
        } catch (error: Throwable) {
            // A partial write or projection cannot be retried as a coherent stream.
            closed = true
            throw error
        }
        println("[${tier}${if (diagnostic) "-diagnostic" else ""}] $line")
    }

    @Synchronized fun finish(failure: Throwable?) {
        check(!closed) { "session evidence is already closed" }
        closed = true
        val incomplete = if (failure == null && teleSoak?.result(true)?.get("scenario_completed") == false)
            IllegalStateException("Tele Soak did not complete its required itinerary") else null
        val actualFailure = failure ?: incomplete
        append("session_finished", mapOf("success" to (actualFailure == null && !diagnostic),
            "diagnostic_complete" to (actualFailure == null && diagnostic), "failure" to actualFailure?.stackTraceToString()))
        summary(if (actualFailure != null) "failed" else if (diagnostic) "diagnostic" else "passed", actualFailure?.message)
        println("evidence: $directory")
        if (failure == null && incomplete != null) throw incomplete
    }

    private fun summary(status: String, failure: String?) {
        val temp = directory.resolve(".run.json.tmp")
        val data = linkedMapOf<String, Any?>(
            "schema" to "bc.session_run.v2", "run_id" to runId, "tier" to tier, "status" to status,
            "started_at" to started.toString(), "updated_at" to Instant.now().toString(),
            "candidates" to pair.document(), "failure" to failure, "fixture" to fixture.toString(),
            "diagnostic" to diagnostic, "acceptance_eligible" to !diagnostic,
        )
        teleSoak?.let { receipt ->
            data.putAll(receipt.result(status == "passed"))
            if (status != "running") data["events_sha256"] = Hashes.sha256(directory.resolve("events.jsonl"))
        }
        mapper.writerWithDefaultPrettyPrinter().writeValue(temp.toFile(), data)
        Files.move(temp, directory.resolve("run.json"), StandardCopyOption.ATOMIC_MOVE, StandardCopyOption.REPLACE_EXISTING)
    }
}

class ManagedProcess(
    val name: String,
    command: List<String>,
    cwd: Path,
    val log: Path,
    environment: Map<String, String> = emptyMap(),
) : AutoCloseable {
    private val process: Process
    private val input: BufferedWriter
    private val tracker: ProcessTracker

    init {
        log.parent.createDirectories()
        val builder = ProcessBuilder(command).directory(cwd.toFile()).redirectErrorStream(true)
            .redirectOutput(ProcessBuilder.Redirect.appendTo(log.toFile()))
        builder.environment().putAll(environment)
        process = builder.start()
        val (writer, owner) = initialiseStartedProcess(process) { it.outputStream.bufferedWriter() }
        input = writer
        tracker = owner
    }

    val alive: Boolean get() = process.isAlive
    val pid: Long get() = process.pid()
    internal val trackedPids: Set<Long> get() = tracker.trackedPids()
    internal val processStarts: Map<Long, Instant> get() = tracker.processStarts()

    fun send(line: String) {
        check(process.isAlive) { "$name is not running; see $log" }
        input.write(line); input.newLine(); input.flush()
    }

    fun waitForLog(pattern: Regex, timeout: Duration, description: String) =
        waitUntil(timeout, description) { pattern.containsMatchIn(if (log.exists()) log.readText() else "") }

    fun waitUntil(timeout: Duration, description: String, condition: () -> Boolean) {
        val deadline = System.nanoTime() + timeout.toNanos()
        while (true) {
            if (condition()) return
            check(alive) { "$name exited before $description; see $log" }
            if (System.nanoTime() >= deadline) {
                captureDiagnostics(log.parent.resolve("$name-timeout"))
                error("timed out waiting for $description; see $log")
            }
            Thread.sleep(250)
        }
    }

    fun waitForExit(timeout: Duration): Int {
        if (!process.waitFor(timeout.toMillis(), TimeUnit.MILLISECONDS)) {
            captureDiagnostics(log.parent.resolve("$name-stop-timeout"))
            error("$name did not exit within $timeout; see $log")
        }
        return process.exitValue()
    }

    fun captureDiagnostics(prefix: Path) {
        fun probe(command: List<String>, timeoutSeconds: Long, file: Path? = null) {
            try {
                val builder = ProcessBuilder(command).redirectErrorStream(true)
                    .redirectOutput(file?.let { ProcessBuilder.Redirect.to(it.toFile()) } ?: ProcessBuilder.Redirect.DISCARD)
                val child = builder.start()
                val (_, owner) = initialiseStartedProcess(child) { Unit }
                awaitDiagnosticProbe(child, Duration.ofSeconds(timeoutSeconds)) { owner.stop(Duration.ZERO) }
            } catch (interrupted: InterruptedException) {
                Thread.currentThread().interrupt()
                throw interrupted
            } catch (failure: Exception) {
                if (Thread.currentThread().isInterrupted) throw failure
                val errorLog = prefix.resolveSibling("${prefix.fileName}-diagnostic-errors.txt")
                val message = "${command.first()}: ${failure.message ?: failure.javaClass.simpleName}\n"
                try { Files.writeString(errorLog, message, StandardOpenOption.CREATE, StandardOpenOption.APPEND) }
                catch (_: java.io.IOException) { System.err.print(message) }
            }
        }
        probe(listOf("ps", "-ef", "--forest"), 10, prefix.resolveSibling("${prefix.fileName}-processes.txt"))
        val descendants = process.descendants().use { it.toList() }
        (listOf(process.toHandle()) + descendants).filter { it.isAlive }.forEach { handle ->
            // A saturated Minecraft client may not service jcmd attach requests.
            if (name == "client" && handle.info().command().orElse("").endsWith("/java"))
                probe(listOf("kill", "-QUIT", handle.pid().toString()), 2)
            probe(listOf("jcmd", handle.pid().toString(), "Thread.print"), 10,
                prefix.resolveSibling("${prefix.fileName}-${handle.pid()}-threads.txt"))
        }
    }

    fun stop(timeout: Duration = Duration.ofSeconds(20)) {
        runCatching { input.close() }
        tracker.stop(timeout)
    }
    override fun close() = stop()
}

internal fun awaitDiagnosticProbe(process: Process, deadline: Duration, cleanup: () -> Unit) {
    var primary: Throwable? = null
    try {
        check(process.waitFor(deadline.toMillis(), TimeUnit.MILLISECONDS)) { "diagnostic helper timed out" }
        check(process.exitValue() == 0) { "diagnostic helper exited ${process.exitValue()}" }
    } catch (failure: Throwable) {
        primary = failure
        throw failure
    } finally {
        val wasInterrupted = Thread.interrupted() || primary is InterruptedException
        try { cleanup() } catch (failure: Throwable) {
            if (primary == null) throw failure
            if (primary !== failure) primary.addSuppressed(failure)
        } finally { if (wasInterrupted) Thread.currentThread().interrupt() }
    }
}

object Commands {
    fun run(command: List<String>, cwd: Path, log: Path, environment: Map<String, String> = emptyMap(), timeout: Duration = Duration.ofMinutes(30)) {
        ManagedProcess("preparation", command, cwd, log, environment).use { process ->
            check(process.waitForExit(timeout) == 0) { "command failed: ${command.joinToString(" ")}; see $log" }
        }
    }
}

/** Incremental, byte-offset view of one append-only log. Only complete UTF-8 lines are exposed. */
internal class LogCursor(private val path: Path, offset: Long = 0, private val maxPollBytes: Int = 256 * 1024,
                         private val maxLineBytes: Int = 4 * 1024 * 1024) {
    internal data class Batch(val lines: List<String>, val observedEnd: Long)
    private val partial = java.io.ByteArrayOutputStream()
    var nextOffset: Long = offset
        private set

    init { require(offset >= 0 && maxPollBytes > 0 && maxLineBytes > 0) }

    fun poll(endAt: Long? = null): Batch = Files.newByteChannel(path).use { channel ->
        val size = channel.size()
        check(size >= nextOffset && (endAt == null || size >= endAt)) { "log was truncated during the session: $path" }
        val observedEnd = endAt ?: size
        require(observedEnd >= nextOffset) { "log scan cannot move backwards: $path" }
        val count = minOf((observedEnd - nextOffset), maxPollBytes.toLong()).toInt()
        if (count == 0) return@use Batch(emptyList(), observedEnd)
        val buffer = java.nio.ByteBuffer.allocate(count)
        channel.position(nextOffset)
        while (buffer.hasRemaining()) {
            check(channel.read(buffer) > 0) { "log was truncated or stalled during the session: $path" }
        }
        val bytes = buffer.array()
        val lines = mutableListOf<String>()
        fun append(start: Int, end: Int) {
            check(end - start <= maxLineBytes - partial.size()) { "log line exceeds the fixture scan limit: $path" }
            partial.write(bytes, start, end - start)
        }
        var start = 0
        for (index in bytes.indices) if (bytes[index] == '\n'.code.toByte()) {
            append(start, index)
            lines.add(partial.toString(Charsets.UTF_8).removeSuffix("\r"))
            partial.reset()
            start = index + 1
        }
        append(start, bytes.size)
        nextOffset += count
        Batch(lines, observedEnd)
    }

    fun anyLine(predicate: (String) -> Boolean): Boolean = poll().lines.any(predicate)

    /** For a stopped process, read the finite final suffix without holding it in memory. */
    fun anyFinalLine(predicate: (String) -> Boolean): Boolean {
        val end = Files.size(path)
        do {
            if (poll(end).lines.any(predicate)) return true
        } while (nextOffset < end)
        return false
    }
}

fun freePort(): Int = ServerSocket(0).use { it.localPort }
