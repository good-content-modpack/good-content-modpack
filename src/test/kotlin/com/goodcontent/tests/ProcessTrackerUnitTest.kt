package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.time.Duration
import java.time.Instant
import java.util.Optional
import java.util.concurrent.CompletableFuture
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger
import java.util.stream.Stream

/** Mock process handles only; no process or OS signal is created by these tests. */
class ProcessTrackerUnitTest {
    private class Handle(private val id: Long, time: Long) : ProcessHandle {
        @Volatile var running = true
        var started = Instant.ofEpochSecond(time)
        var spawn: () -> Stream<ProcessHandle> = { Stream.empty() }
        var onTerm: () -> Unit = { running = false }
        var metadataFailure: RuntimeException? = null
        var term = 0
        var kill = 0
        override fun pid() = id
        override fun isAlive() = running
        override fun destroy(): Boolean { term++; onTerm(); return !running }
        override fun destroyForcibly(): Boolean { kill++; running = false; return true }
        override fun supportsNormalTermination() = true
        override fun children(): Stream<ProcessHandle> = spawn()
        override fun descendants(): Stream<ProcessHandle> = spawn()
        override fun parent(): Optional<ProcessHandle> = Optional.empty()
        override fun onExit(): CompletableFuture<ProcessHandle> = CompletableFuture()
        override fun info(): ProcessHandle.Info {
            metadataFailure?.let { failure -> metadataFailure = null; throw failure }
            return object : ProcessHandle.Info {
                override fun startInstant() = Optional.of(started)
                override fun command(): Optional<String> = Optional.empty()
                override fun commandLine(): Optional<String> = Optional.empty()
                override fun arguments(): Optional<Array<String>> = Optional.empty()
                override fun totalCpuDuration(): Optional<Duration> = Optional.empty()
                override fun user(): Optional<String> = Optional.empty()
            }
        }
        override fun compareTo(other: ProcessHandle) = pid().compareTo(other.pid())
    }

    @Test fun independentlyObservedNewLifetimeWithSamePidReceivesItsOwnSignal() {
        val root = Handle(10, 1)
        val first = Handle(11, 2)
        val replacement = Handle(11, 3)
        var child = first
        root.spawn = { Stream.of(child) }
        root.onTerm = { /* keep the ancestor available across both observations */ }
        first.onTerm = { first.running = false; child = replacement }
        replacement.onTerm = { replacement.running = false; root.running = false }
        val tracker = ProcessTracker(root, observer = null)
        tracker.stop(Duration.ofSeconds(2), Duration.ZERO)
        assertEquals(1, first.term)
        assertEquals(1, replacement.term)
        assertEquals(replacement.started, tracker.processStarts()[11])
    }

    @Test fun reusedPidIsNotOwnedUnlessIndependentlyObservedAsADescendant() {
        val root = Handle(20, 1)
        val child = Handle(21, 2)
        root.spawn = { Stream.of(child) }
        val tracker = ProcessTracker(root, observer = null)
        root.spawn = { Stream.empty() }
        child.started = Instant.ofEpochSecond(3) // Underlying identity changed outside the tracked tree.
        tracker.stop(Duration.ZERO, Duration.ZERO)
        assertEquals(0, child.term + child.kill)
        assertTrue(child.running)
    }

    @Test fun transientMetadataFailureDoesNotStopObservationButKeepsCensusUnqualified() {
        val root = Handle(30, 1)
        val first = Handle(31, 2)
        val second = Handle(32, 3)
        val fault = IllegalStateException("transient metadata error")
        first.metadataFailure = fault
        root.spawn = { Stream.of(first, second) }
        val tracker = ProcessTracker(root, observer = null)
        assertTrue(32L in tracker.trackedPids())
        val failure = assertThrows(ProcessCleanupException::class.java) { tracker.stop(Duration.ZERO, Duration.ZERO) }
        assertSame(fault, failure.cause)
        assertFalse(first.running)
        assertFalse(second.running)
    }

    @Test fun shutdownWaitsForInflightChildDiscoveryAfterParentExit() {
        val root = Handle(40, 1)
        val child = Handle(41, 2)
        val reads = AtomicInteger()
        val scanning = CountDownLatch(1)
        val release = CountDownLatch(1)
        root.spawn = {
            if (reads.incrementAndGet() == 1) Stream.empty() else Stream.of<ProcessHandle>(child).peek {
                scanning.countDown()
                check(release.await(5, TimeUnit.SECONDS))
            }
        }
        val tracker = ProcessTracker(root)
        try {
            assertTrue(scanning.await(5, TimeUnit.SECONDS))
            root.running = false
            val startedStop = CountDownLatch(1)
            val cleanup = CompletableFuture.runAsync {
                startedStop.countDown()
                tracker.stop(Duration.ZERO, Duration.ZERO)
            }
            assertTrue(startedStop.await(5, TimeUnit.SECONDS))
            assertFalse(cleanup.isDone)
            release.countDown()
            cleanup.get(5, TimeUnit.SECONDS)
            assertFalse(child.running)
        } finally {
            release.countDown()
            tracker.stop(Duration.ZERO, Duration.ZERO)
        }
    }

    @Test fun trackerConstructionFailureStillCleansAlreadyStartedTree() {
        val root = Handle(50, 1)
        val child = Handle(51, 2)
        root.spawn = { Stream.of(child) }
        val process = object : Process() {
            override fun getOutputStream() = ByteArrayOutputStream()
            override fun getInputStream() = ByteArrayInputStream(byteArrayOf())
            override fun getErrorStream() = ByteArrayInputStream(byteArrayOf())
            override fun waitFor() = 0
            override fun exitValue() = if (root.running) throw IllegalThreadStateException() else 0
            override fun destroy() { root.destroy() }
            override fun destroyForcibly(): Process { root.destroyForcibly(); return this }
            override fun isAlive() = root.running
            override fun toHandle(): ProcessHandle = root
        }
        val init = IllegalStateException("observer cannot initialize")
        val failure = assertThrows(IllegalStateException::class.java) {
            initialiseStartedProcess(process, { throw init }) { fail<Unit>("input must not open after tracker failure") }
        }
        assertSame(init, failure)
        assertFalse(root.running)
        assertFalse(child.running)
    }
}
