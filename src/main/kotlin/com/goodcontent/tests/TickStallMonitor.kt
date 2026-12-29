package com.goodcontent.tests

import java.nio.ByteBuffer
import java.nio.file.Files
import java.nio.file.Path
import java.util.concurrent.TimeUnit
import kotlin.concurrent.thread

// Remote fresh-terrain hops can exceed 30 s even when generation is making progress.
// Use the stock server bound for those tiers only, including the out-of-process fallback.
internal val SessionTier.tickWatchdogSeconds: Int get() = if (isTeleSoak) 60 else 30

/** One continuous START without an END, not a TPS average or an unanswered client message. */
internal class TickDeadline(tier: SessionTier = SessionTier.SMOKE) {
    val limit = tier.tickWatchdogSeconds
    private var sample = 0L
    private var since = 0L
    private var next = 0
    private val thresholds = intArrayOf(3, 5, 10, 20, 25, 30, 45, 55, 60).takeWhile { it <= limit }

    fun observe(sequence: Long, now: Long): Int? {
        if (sample != sequence) {
            sample = sequence
            since = now
            next = 0
        }
        if (sequence % 2L != 1L || next == thresholds.size) return null
        return if (now - since >= thresholds[next] * 1_000_000_000L) thresholds[next++] else null
    }
}

/** The stock dedicated watchdog enforces the deadline even if this external observer is killed. */
internal class TickStallMonitor(private val owner: Long, private val clock: Path,
                               private val output: Path, private val jcmd: Path,
                               private val tier: SessionTier) : AutoCloseable {
    private var target: ProcessHandle? = null
    private var deadline = TickDeadline(tier)
    private val worker = thread(name = "fixture-tick-observer", isDaemon = true) {
        try {
            while (true) {
                Thread.sleep(100)
                if (!Files.isRegularFile(clock) || Files.size(clock) != 16L) continue
                val data = ByteBuffer.wrap(Files.readAllBytes(clock))
                if (data.remaining() != 16) continue
                val pid = data.long
                val tick = data.long
                if (pid <= 0 || tick <= 0) continue
                if (target?.pid() != pid) {
                    val root = ProcessHandle.of(owner).orElse(null) ?: break
                    target = if (pid == owner) root else root.descendants().use { children ->
                        children.filter { it.pid() == pid }.findFirst().orElse(null)
                    }
                    deadline = TickDeadline(tier)
                }
                val process = target ?: continue
                if (!process.isAlive) continue
                val seconds = deadline.observe(tick, System.nanoTime()) ?: continue
                val dir = Files.createDirectories(output.resolve("$pid-$tick"))
                val proc = Path.of("/proc", pid.toString())
                val metrics = listOf("stat", "status", "io", "schedstat").joinToString("\n") { name ->
                    runCatching { Files.readString(proc.resolve(name)) }.getOrDefault("$name unavailable")
                }
                Files.writeString(dir.resolve("$seconds.metrics"), "${java.time.Instant.now()}\n$metrics")
                if (seconds == deadline.limit) {
                    // Fallback if the Minecraft watchdog itself is stalled. Re-read both fields
                    // and act only on the original owned process, never a replacement server.
                    val finalSample = ByteBuffer.wrap(Files.readAllBytes(clock))
                    if (finalSample.remaining() == 16 && finalSample.long == pid && finalSample.long == tick && process.isAlive) {
                        Files.writeString(dir.resolve("deadline.txt"), "Fixture tick $tick exceeded $seconds seconds\n")
                        process.destroy()
                    }
                    continue
                }
                if (process.isAlive) {
                    val args = if (seconds == 3) listOf("GC.heap_info") else listOf("Thread.print", "-l")
                    val diagnostic = ProcessBuilder(listOf(jcmd.toString(), pid.toString()) + args)
                        .redirectErrorStream(true).redirectOutput(dir.resolve("$seconds.txt").toFile()).start()
                    try { diagnostic.waitFor(1500, TimeUnit.MILLISECONDS) }
                    finally { if (diagnostic.isAlive) diagnostic.destroyForcibly() }
                }
            }
        } catch (_: InterruptedException) {
            // Fixture cleanup, including the controlled Industrial Heat restart.
        } catch (failure: Exception) {
            Files.createDirectories(output)
            Files.writeString(output.resolve("observer-$owner.error"), failure.stackTraceToString())
        }
    }

    override fun close() {
        worker.interrupt()
        worker.join(2500)
        check(!worker.isAlive) { "tick observer failed to stop" }
    }
}
