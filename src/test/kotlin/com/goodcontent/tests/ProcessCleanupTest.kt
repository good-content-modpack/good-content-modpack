package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Tag
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.InputStream
import java.io.OutputStream
import java.nio.file.Path
import java.time.Duration
import java.util.Optional
import java.util.concurrent.CompletableFuture
import java.util.concurrent.TimeUnit
import java.util.stream.Stream
import kotlin.io.path.readText

@Tag("fast")
class ProcessCleanupTest {
    private fun start(root: Path, script: String) = ManagedProcess(
        "cleanup-probe", listOf("python3", "-u", "-c", script), root, root.resolve("probe.log"),
    )

    private fun await(description: String, predicate: () -> Boolean) {
        val deadline = System.nanoTime() + Duration.ofSeconds(5).toNanos()
        while (!predicate() && System.nanoTime() < deadline) Thread.sleep(20)
        assertTrue(predicate(), description)
    }

    @Test
    fun closesAnOrdinaryProcessAndCanCloseAgain(@TempDir root: Path) {
        val process = start(root, "import time; print('ready'); time.sleep(60)")
        try {
            process.waitForLog(Regex("ready"), Duration.ofSeconds(5), "probe readiness")
            process.stop(Duration.ofSeconds(1))
            assertFalse(process.alive)
            process.close()
        } finally { ProcessHandle.of(process.pid).ifPresent { it.destroyForcibly() } }
    }

    @Test
    fun escalatesWhenTheProcessIgnoresTermination(@TempDir root: Path) {
        val process = start(root, "import signal,time; signal.signal(signal.SIGTERM, signal.SIG_IGN); print('ready'); time.sleep(60)")
        try {
            process.waitForLog(Regex("ready"), Duration.ofSeconds(5), "signal handler installation")
            assertTimeoutPreemptively(Duration.ofSeconds(8)) { process.stop(Duration.ofMillis(100)) }
            assertFalse(process.alive)
        } finally { ProcessHandle.of(process.pid).ifPresent { it.destroyForcibly() } }
    }

    @Test
    fun retainsAndTerminatesAChildAfterItsParentExits(@TempDir root: Path) {
        val process = start(root, """
            import subprocess,sys
            child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])
            print('child=' + str(child.pid))
            input()
        """.trimIndent())
        var child: ProcessHandle? = null
        try {
            process.waitForLog(Regex("child=\\d+"), Duration.ofSeconds(5), "child creation")
            val pid = Regex("child=(\\d+)").find(process.log.readText())!!.groupValues[1].toLong()
            child = ProcessHandle.of(pid).orElseThrow()
            await("child must be observed before the parent exits") { pid in process.trackedPids }
            process.send("exit")
            await("parent must exit independently") { !process.alive }
            assertTrue(child.isAlive)
            process.stop(Duration.ofMillis(100))
            assertFalse(child.isAlive)
        } finally {
            child?.destroyForcibly()
            ProcessHandle.of(process.pid).ifPresent { it.destroyForcibly() }
        }
    }

    @Test
    fun cleanupAttemptsEveryFixtureAndReportsSurvivingPids() {
        val closed = mutableListOf<String>()
        val original = ProcessCleanupException(listOf(123L, 456L))
        val later = IllegalStateException("display cleanup failed")
        var event: Map<String, Any?>? = null
        val error = assertThrows(IllegalStateException::class.java) {
            cleanupFixtures(listOf(
                AutoCloseable { closed.add("client"); throw original },
                AutoCloseable { closed.add("server") },
                AutoCloseable { closed.add("display"); throw later },
            )) { event = it }
        }
        assertEquals(listOf("client", "server", "display"), closed)
        assertSame(original, error.cause)
        assertSame(later, error.suppressed.single())
        val reported = requireNotNull(event)
        assertEquals(false, reported["complete"])
        assertEquals(listOf(123L, 456L), reported["surviving_pids"])
    }

    @Test
    fun cleanupReportsCompletionOnlyAfterEveryFixtureClosed() {
        var closed = 0
        cleanupFixtures(listOf(AutoCloseable { closed++ }, AutoCloseable { closed++ })) { event ->
            assertEquals(2, closed)
            assertEquals(true, event["complete"])
            assertEquals(emptyList<Long>(), event["surviving_pids"])
        }
    }

    @Test
    fun evidenceWriteFailureDoesNotMaskCleanupFailure() {
        val cleanup = ProcessCleanupException(listOf(123L))
        val reporting = java.io.IOException("evidence directory is full")
        val error = assertThrows(IllegalStateException::class.java) {
            cleanupFixtures(listOf(AutoCloseable { throw cleanup })) { throw reporting }
        }
        assertSame(cleanup, error.cause)
        assertSame(reporting, error.suppressed.single())
        assertEquals(listOf(123L), (error.cause as ProcessCleanupException).survivingPids)
    }

    @Test
    fun interruptedGraceStillForcesTerminationAndReportsSurvivors() {
        for (survives in listOf(false, true)) {
            var forced = false
            val writer = object : ProcessHandle {
                override fun pid() = 988L
                override fun isAlive() = !forced || survives
                override fun destroy(): Boolean { Thread.currentThread().interrupt(); return true }
                override fun destroyForcibly(): Boolean { forced = true; return !survives }
                override fun supportsNormalTermination() = true
                override fun children(): Stream<ProcessHandle> = Stream.empty()
                override fun descendants(): Stream<ProcessHandle> = Stream.empty()
                override fun parent(): Optional<ProcessHandle> = Optional.empty()
                override fun onExit(): CompletableFuture<ProcessHandle> = CompletableFuture()
                override fun info(): ProcessHandle.Info = ProcessHandle.current().info()
                override fun compareTo(other: ProcessHandle) = pid().compareTo(other.pid())
            }
            val tracker = ProcessTracker(writer, observer = null)
            try {
                val failure = assertThrows(ProcessCleanupException::class.java) {
                    tracker.stop(Duration.ofSeconds(1), Duration.ZERO)
                }
                assertEquals(true, forced)
                assertEquals(true, Thread.currentThread().isInterrupted)
                assertEquals(if (survives) listOf(988L) else emptyList<Long>(), failure.survivingPids)
                assertEquals(InterruptedException::class.java, failure.cause?.javaClass)
            } finally { Thread.interrupted() }
        }
    }

    @Test
    fun eachDiagnosticHelperTimeoutAndInterruptStillCleansItsOwnedProcess() {
        for (tool in listOf("ps", "kill", "jcmd")) for (interrupt in listOf(false, true)) {
            val primary = InterruptedException(tool)
            val killIssue = IllegalStateException("cleanup diagnostic evidence")
            var cleaned = false
            val helper = object : Process() {
                override fun getInputStream() = InputStream.nullInputStream()
                override fun getErrorStream() = InputStream.nullInputStream()
                override fun getOutputStream() = OutputStream.nullOutputStream()
                override fun waitFor(): Int = error("unbounded wait")
                override fun waitFor(timeout: Long, unit: TimeUnit): Boolean { if (interrupt) throw primary; return false }
                override fun exitValue(): Int = error("no exit yet")
                override fun destroy() { cleaned = true }
            }
            try {
                val result = assertThrows(Exception::class.java) {
                    awaitDiagnosticProbe(helper, Duration.ofMillis(1)) { helper.destroy(); throw killIssue }
                }
                assertTrue(cleaned, tool)
                if (interrupt) assertSame(primary, result) else assertTrue(result.message!!.contains("timed out"))
                assertSame(killIssue, result.suppressed.single())
                assertEquals(interrupt, Thread.currentThread().isInterrupted)
            } finally { Thread.interrupted() }
        }
    }

    @Test fun censusCoversNestedMembersOnceAndDiscoversChildrenOfRetainedOrphans() {
        val scans = mutableListOf<Long>()
        class Handle(val id: Long) : ProcessHandle {
            var running = true
            var descendants: List<ProcessHandle> = emptyList()
            override fun pid() = id
            override fun isAlive() = running
            override fun destroy(): Boolean { running = false; return true }
            override fun destroyForcibly() = destroy()
            override fun supportsNormalTermination() = true
            override fun children(): Stream<ProcessHandle> = descendants.stream()
            override fun descendants(): Stream<ProcessHandle> { scans += id; return descendants.stream() }
            override fun parent(): Optional<ProcessHandle> = Optional.empty()
            override fun onExit(): CompletableFuture<ProcessHandle> = CompletableFuture()
            override fun info(): ProcessHandle.Info = ProcessHandle.current().info()
            override fun compareTo(other: ProcessHandle) = id.compareTo(other.pid())
        }
        val root = Handle(1); val nested = Handle(2); val leaf = Handle(3); val orphanChild = Handle(4)
        root.descendants = listOf(nested,leaf); nested.descendants = listOf(leaf)
        val tracker = ProcessTracker(root, observer = null)
        assertEquals(listOf(1L), scans)
        tracker.refresh()
        assertEquals(listOf(1L,1L), scans)
        root.descendants = emptyList(); nested.descendants = listOf(leaf,orphanChild)
        scans.clear()
        tracker.refresh()
        assertEquals(listOf(1L,2L), scans)
        assertEquals(setOf(1L,2L,3L,4L), tracker.trackedPids())
        tracker.stop(Duration.ZERO, Duration.ZERO)
        assertFalse(orphanChild.running)
    }

    @Test
    fun terminationDeadlineFailsWhenAnOperatingSystemHandleRemainsAlive() {
        // A refused signal is an OS boundary condition; do not leave a real unkillable process behind.
        val refusing = object : ProcessHandle {
            override fun pid() = 987L
            override fun isAlive() = true
            override fun destroy() = false
            override fun destroyForcibly() = false
            override fun supportsNormalTermination() = true
            override fun children(): Stream<ProcessHandle> = Stream.empty()
            override fun descendants(): Stream<ProcessHandle> = Stream.empty()
            override fun parent(): Optional<ProcessHandle> = Optional.empty()
            override fun onExit(): CompletableFuture<ProcessHandle> = CompletableFuture()
            override fun info(): ProcessHandle.Info = ProcessHandle.current().info()
            override fun compareTo(other: ProcessHandle) = pid().compareTo(other.pid())
        }
        val tracker = ProcessTracker(refusing)
        val error = assertThrows(ProcessCleanupException::class.java) {
            tracker.stop(Duration.ZERO, Duration.ZERO)
        }
        assertEquals(listOf(987L), error.survivingPids)
    }
}
