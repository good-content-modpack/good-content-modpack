package com.goodcontent.tests

import java.time.Duration
import java.time.Instant
import java.util.concurrent.Executors
import java.util.concurrent.ScheduledExecutorService
import java.util.concurrent.TimeUnit

class ProcessCleanupException(val survivingPids: List<Long>, cause: Throwable? = null) : IllegalStateException(
    if (survivingPids.isEmpty()) "process cleanup could not prove a complete census"
    else "process cleanup failed; surviving PIDs: ${survivingPids.joinToString()}", cause,
)

private fun processObserver(pid: Long) = Executors.newSingleThreadScheduledExecutor { action ->
    Thread(action, "process-tree-$pid").apply { isDaemon = true }
}

/** Retains the exact lifetimes observed beneath the root, including already reparented descendants. */
internal class ProcessTracker(root: ProcessHandle, private val observer: ScheduledExecutorService? = processObserver(root.pid())) {
    private data class Lifetime(val pid: Long, val started: Instant)
    private data class Owned(val identity: Lifetime, val handle: ProcessHandle)
    private val scanLock = Any()
    private val rootPid = root.pid()
    private val handles = mutableMapOf<Long, Owned>()
    private var incomplete: Exception? = null
    private var observing = true

    init {
        try {
            observe(root)
            discover()
            observer?.scheduleWithFixedDelay(::refresh, 0, 25, TimeUnit.MILLISECONDS)
        } catch (failure: Throwable) {
            runCatching { stop(Duration.ofMillis(200), Duration.ofSeconds(2)) }.exceptionOrNull()?.let(failure::addSuppressed)
            throw failure
        }
    }

    private fun issue(failure: Exception) {
        val first = incomplete
        if (first == null) incomplete = failure
        else if (first !== failure && first.suppressed.size < 8) first.addSuppressed(failure)
    }

    private fun inspect(action: () -> Unit) {
        try { action() } catch (failure: Exception) { issue(failure) }
    }

    private fun observe(handle: ProcessHandle) {
        if (!handle.isAlive) return
        val pid = handle.pid()
        val start = handle.info().startInstant().orElse(null)
        if (!handle.isAlive) return
        check(start != null) { "missing start identity for live process $pid" }
        val existing = handles[pid]
        if (existing == null || start.isAfter(existing.identity.started)) handles[pid] = Owned(Lifetime(pid, start), handle)
    }

    private fun alive(owned: Owned): Boolean {
        var verified = false
        inspect {
            if (owned.handle.isAlive) {
                val current = owned.handle.info().startInstant().orElse(null)
                if (owned.handle.isAlive) {
                    check(current != null) { "lost start identity of ${owned.identity.pid}" }
                    verified = current == owned.identity.started
                }
            }
        }
        return verified
    }

    private fun discover() {
        // A root census already includes nested handles. Only scan retained
        // lifetimes that were not reached, since those may have been reparented.
        val previouslyOwned = handles.values.toList()
        val reached = mutableSetOf<Long>()
        fun scan(owned: Owned) {
            if (!reached.add(owned.identity.pid) || !alive(owned)) return
            inspect {
                owned.handle.descendants().use { descendants -> descendants.forEach { child ->
                    if (reached.add(child.pid())) inspect { observe(child) }
                } }
            }
        }
        handles[rootPid]?.let(::scan)
        previouslyOwned.forEach(::scan)
    }

    internal fun refresh() = synchronized(scanLock) { if (observing) discover() }
    internal fun trackedPids(): Set<Long> = synchronized(scanLock) { handles.keys.toSet() }
    internal fun processStarts(): Map<Long, Instant> = synchronized(scanLock) { handles.mapValues { it.value.identity.started } }

    @Synchronized
    fun stop(grace: Duration, force: Duration = Duration.ofSeconds(5)) {
        require(!grace.isNegative && !force.isNegative)
        observer?.shutdown() // Do not interrupt discovery before it publishes already-observed descendants.
        var interruption: InterruptedException? = null
        fun interrupted(error: InterruptedException) { if (interruption == null) interruption = error }
        if (Thread.interrupted()) interrupted(InterruptedException("interrupted before process cleanup"))
        try {
            synchronized(scanLock) {
                observing = false
                terminate(false, if (interruption == null) grace else Duration.ZERO) { error ->
                    interrupted(error)
                    false // Skip the remaining grace period, not the forced pass.
                }
                terminate(true, force) { error ->
                    interrupted(error)
                    true // Keep the bounded force deadline even under interruption.
                }
                discover()
                val survivors = handles.values.filter(::alive).map { it.identity.pid }.sorted()
                if (Thread.interrupted()) interrupted(InterruptedException("interrupted during process cleanup"))
                if (survivors.isNotEmpty() || incomplete != null || interruption != null) {
                    val failure = ProcessCleanupException(survivors, incomplete ?: interruption)
                    if (incomplete != null) interruption?.let(failure::addSuppressed)
                    throw failure
                }
            }
        } finally {
            observer?.shutdownNow()
            if (interruption != null) Thread.currentThread().interrupt()
        }
    }

    private fun terminate(force: Boolean, timeout: Duration, onInterrupt: (InterruptedException) -> Boolean) {
        val signalled = mutableSetOf<Lifetime>()
        val deadline = System.nanoTime() + timeout.toNanos()
        do {
            discover()
            val live = handles.values.filter(::alive).sortedByDescending { it.identity.pid }
            if (live.isEmpty()) return
            live.filter { signalled.add(it.identity) && alive(it) }.forEach { owned ->
                inspect { if (force) owned.handle.destroyForcibly() else owned.handle.destroy() }
            }
            if (System.nanoTime() >= deadline) return
            try { Thread.sleep(25) } catch (error: InterruptedException) { if (!onInterrupt(error)) return }
        } while (true)
    }
}

/** A child starts before its input/observer resources exist; it still needs a cleanup owner on failure. */
internal fun <T> initialiseStartedProcess(process: Process, startTracker: (ProcessHandle) -> ProcessTracker = { ProcessTracker(it) },
                                         openInput: (Process) -> T): Pair<T, ProcessTracker> {
    var tracker: ProcessTracker? = null
    try {
        val observed = startTracker(process.toHandle())
        tracker = observed
        return openInput(process) to observed
    } catch (failure: Throwable) {
        try {
            (tracker ?: ProcessTracker(process.toHandle(), observer = null)).stop(Duration.ofMillis(200), Duration.ofSeconds(2))
        } catch (cleanup: Throwable) {
            if (cleanup !== failure) failure.addSuppressed(cleanup)
            // ProcessBuilder also retains the exact direct child if the OS refused the handle census.
            try {
                if (process.isAlive) {
                    process.destroyForcibly()
                    if (!process.waitFor(2, TimeUnit.SECONDS)) throw ProcessCleanupException(listOf(process.pid()))
                }
            } catch (fallback: Throwable) {
                if (fallback !== failure) failure.addSuppressed(fallback)
            }
        }
        throw failure
    }
}

/** Always attempts every resource; failures retain their original exception and PID details. */
fun closeAll(vararg resources: AutoCloseable?) {
    val failures = resources.filterNotNull().mapNotNull { resource ->
        try { resource.close(); null } catch (failure: Exception) { failure }
    }
    if (failures.isNotEmpty()) {
        val combined = IllegalStateException("${failures.size} fixture cleanup operation(s) failed", failures.first())
        failures.drop(1).forEach(combined::addSuppressed)
        throw combined
    }
}

fun cleanupFixtures(resources: List<AutoCloseable>, report: (Map<String, Any?>) -> Unit) {
    val failure = runCatching { closeAll(*resources.toTypedArray()) }.exceptionOrNull()
    fun survivingPids(error: Throwable?): List<Long> = when (error) {
        null -> emptyList()
        else -> (if (error is ProcessCleanupException) error.survivingPids else emptyList()) +
            survivingPids(error.cause) + error.suppressed.flatMap(::survivingPids)
    }
    val reportingFailure = runCatching {
        report(mapOf(
            "complete" to (failure == null),
            "surviving_pids" to survivingPids(failure).distinct().sorted(),
            "error" to failure?.let { it.cause?.message ?: it.message },
        ))
    }.exceptionOrNull()
    if (failure != null) {
        reportingFailure?.let(failure::addSuppressed)
        throw failure
    }
    if (reportingFailure != null) throw reportingFailure
}
