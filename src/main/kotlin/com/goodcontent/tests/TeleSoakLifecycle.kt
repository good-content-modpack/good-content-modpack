package com.goodcontent.tests

import java.time.Duration

/** Bounded, one-client Tele Soak protocol. Runtime probes must be real server/client observations. */
interface TeleSoakDriver : SessionDriver {
    /** The complete live ServerLevel registry, before applying the Tele Soak blacklist. */
    fun registeredDimensions(progress: () -> Unit): List<String>
    /** Confirm a live destination and spectator safety without generating its remote chunk. */
    fun prepareLanding(dimension: String, progress: () -> Unit)
    /** A fresh, unvisited chunk at least 10,000 blocks from the last landing in this dimension.
     * The disposable test player is a spectator; remote terrain is not pre-generated. */
    fun teleportTo(dimension: String, deadline: ProbeDeadline)
    /** A live-client receipt during a hop; arrival is separately proven by a dimension-conditional marker. */
    fun heartbeatDuringArrival(deadline: ProbeDeadline)
    /** Wait for both server-player dimension and a fresh receipt in the connected client; call heartbeat while waiting. */
    fun verifyArrival(dimension: String, deadline: ProbeDeadline, progress: (ProbeDeadline) -> Unit)
    /** Refresh through a dimension-qualified client receipt before the previous lease expires. */
    fun heartbeatInDimension(dimension: String, deadline: ProbeDeadline?)
    /** Refuse a vanished player, changed dimension, or stale client receipt. */
    fun ensureInDimension(dimension: String, deadline: ProbeDeadline?)
    /** Actual server TPS measured over a current sample; no warmup trimming or fabricated 20 TPS. */
    fun currentTps(deadline: ProbeDeadline): Double
    fun teleSoakEvent(name: String, fields: Map<String, Any>)
}

/** An absolute monotonic deadline reused through nested blocking probes. */
class ProbeDeadline(private val clock: () -> Long, private val expires: Long) {
    fun remainingNanos(): Long = expires - clock()
    fun requireOpen(label: String): Duration = requireOpenAt(clock(), label)
    fun requireOpenAt(observed: Long, label: String): Duration {
        val left = expires - observed
        check(left > 0) { "$label exceeded its deadline" }
        return Duration.ofNanos(left)
    }
    // Both budgets share the same monotonic clock domain. Compare their cutoffs
    // directly so choosing a bound cannot accidentally grant elapsed time back.
    fun earlier(other: ProbeDeadline?): ProbeDeadline =
        if (other != null && other.expires - expires < 0) other else this
}

private val SECOND = Duration.ofSeconds(1).toNanos()
// Target 12s client receipts; allow a bounded 30s delayed server console response.
// A gap >2s still resets the continuous TPS stability window.
private val HEARTBEAT = Duration.ofSeconds(12).toNanos()
// Keep three minutes between departures rather than compressing ten moves into a shorter dwell.
private val OVERWORLD_INTERVAL = Duration.ofMinutes(3)
internal val OVERWORLD_RELOCATIONS = OVERWORLD_DWELL.dividedBy(OVERWORLD_INTERVAL).toInt()
internal fun overworldRelocationOffset(ordinal: Int): Duration {
    require(ordinal in 1..OVERWORLD_RELOCATIONS)
    return OVERWORLD_INTERVAL.multipliedBy(ordinal.toLong())
}
private const val STRESS_RELOCATIONS = 10
private val RECOVERY = Duration.ofSeconds(120).toNanos()
private val STABILITY = Duration.ofSeconds(30).toNanos()
private const val MIN_TPS = 19.0
private val DIMENSION_ID = Regex("[a-z0-9_.-]+:[a-z0-9_./-]+")
internal val TELE_SOAK_DIMENSION_BLACKLIST = setOf("minecraft:the_end", "rats:ratlantis", "ae2:spatial_storage")

/** Full sweep: one initial landing and one relocation per eligible dimension.
 * Absolute slots absorb travel jitter; recovery is mandatory even after the target. */
internal fun runTeleSoak(driver: TeleSoakDriver, clock: SessionClock, replay: DiagnosticReplay? = null,
    overworldOnly: Boolean = false, terrainStress: Boolean = false) {
    require(!overworldOnly || replay == null) { "10-minute Overworld Tele Soak cannot replay a partial dwell" }
    require((replay?.failedHop?.circuit ?: 0) == 0) { "nonzero Tele Soak circuit checkpoints are not replayable" }
    var nextHeartbeat = clock.nanos() + HEARTBEAT
    fun maintainConnection() {
        driver.ensureConnected()
        if (clock.nanos() >= nextHeartbeat) {
            driver.heartbeat()
            nextHeartbeat = clock.nanos() + HEARTBEAT
        }
    }
    val registered = driver.registeredDimensions(::maintainConnection)
    require(registered.size in 1..64 && registered.size == registered.toSet().size &&
        "minecraft:overworld" in registered && registered.all(DIMENSION_ID::matches)) {
        "invalid or incomplete live dimension roster: $registered"
    }
    val dimensions = (if (overworldOnly) listOf("minecraft:overworld")
        else registered.filterNot { it in TELE_SOAK_DIMENSION_BLACKLIST }.sortedDescending()).let { discovered ->
        replay?.roster?.let { previous ->
            require(previous.size == discovered.size && previous.toSet() == discovered.toSet()) {
                "diagnostic replay roster changed; skipped dimensions cannot be trusted"
            }
            previous
        } ?: discovered
    }
    driver.teleSoakEvent("dimension_roster", mapOf("dimensions" to dimensions, "count" to dimensions.size,
        "registered_dimensions" to registered.sorted(),
        "excluded_dimensions" to registered.filter { it !in dimensions }.sorted()))
    // Register destinations without generating or pre-loading remote target chunks.
    dimensions.forEach { driver.prepareLanding(it, ::maintainConnection) }
    fun tick(dimension: String, deadline: ProbeDeadline? = null, forceReceipt: Boolean = false) {
        driver.ensureConnected()
        deadline?.requireOpen("dimension recovery in $dimension")
        if (forceReceipt || clock.nanos() >= nextHeartbeat) {
            driver.heartbeatInDimension(dimension, deadline)
            nextHeartbeat = clock.nanos() + HEARTBEAT
        }
        driver.ensureInDimension(dimension, deadline)
        deadline?.requireOpen("dimension recovery in $dimension")
    }
    fun visit(dimension: String, circuit: Int, relocation: Int = 0) {
        driver.ensureConnected()
        val started = clock.nanos()
        val cutoff = started + RECOVERY
        val deadline = ProbeDeadline(clock::nanos, cutoff)
        val fields = mapOf("dimension" to dimension, "circuit" to circuit, "relocation" to relocation)
        driver.teleSoakEvent(if (relocation == 0) "hop_started" else "relocation_started", fields)
        driver.teleportTo(dimension, deadline)
        deadline.requireOpen("travel to $dimension")
        driver.verifyArrival(dimension, deadline) { arrivalBudget ->
            driver.ensureConnected()
            arrivalBudget.requireOpen("arrival in $dimension")
            if (clock.nanos() >= nextHeartbeat) {
                driver.heartbeatDuringArrival(arrivalBudget)
                nextHeartbeat = clock.nanos() + HEARTBEAT
            }
        }
        tick(dimension, deadline)
        val arrival = clock.nanos()
        driver.teleSoakEvent(if (relocation == 0) "arrival_verified" else "relocation_arrival_verified",
            fields + ("hop_seconds" to (arrival - started) / 1e9))
        var stableSince: Long? = null
        var priorSample: Long? = null
        while (true) {
            tick(dimension, deadline)
            val tps = driver.currentTps(deadline)
            require(tps.isFinite() && tps >= 0.0 && tps <= 20.0001) { "invalid TPS sample for $dimension: $tps" }
            val at = clock.nanos()
            check(at < cutoff) { "TPS recovery deadline exceeded after hop to $dimension (relocation $relocation)" }
            driver.teleSoakEvent(if (relocation == 0) "tps_sample" else "relocation_tps_sample",
                fields + mapOf("elapsed_seconds" to (at - arrival) / 1e9, "tps" to tps))
            stableSince = if (tps >= MIN_TPS) {
                if (stableSince == null || priorSample?.let { at - it > 2 * SECOND } == true) at else stableSince
            } else null
            priorSample = at
            if (stableSince?.let { at - it >= STABILITY } == true) break
            check(at + SECOND < cutoff) {
                "TPS failed to recover to $MIN_TPS for 30 continuous seconds within 120 seconds in $dimension (relocation $relocation)"
            }
            clock.sleep(Duration.ofSeconds(1))
        }
        driver.teleSoakEvent(if (relocation == 0) "tps_stable" else "relocation_tps_stable",
            fields + ("recovery_seconds" to (clock.nanos() - arrival) / 1e9))
    }
    val duration = if (overworldOnly) OVERWORLD_DWELL else DIMENSION_SWEEP
    if (!overworldOnly) driver.teleSoakEvent("sweep_started", mapOf("required_seconds" to duration.seconds))
    val sweepStart = clock.nanos()
    val budget = duration.toNanos()
    val count = when {
        !overworldOnly -> 1
        terrainStress -> STRESS_RELOCATIONS
        else -> OVERWORLD_RELOCATIONS
    }
    fun dwell(index: Int, dimension: String) {
        visit(dimension, circuit = 0)
        val from = clock.nanos()
        val end = if (overworldOnly) from + budget else sweepStart + budget * (index + 1) / dimensions.size
        driver.teleSoakEvent("dwell_started", mapOf("dimension" to dimension,
            "required_seconds" to if (overworldOnly) duration.seconds else STABILITY / SECOND,
            "required_fresh_relocations" to count))
        fun waitUntil(next: Long) {
            while (clock.nanos() < next) {
                tick(dimension)
                val remaining = next - clock.nanos()
                if (remaining > 0) clock.sleep(Duration.ofNanos(minOf(SECOND, remaining)))
            }
        }
        (1..count).forEach { relocation ->
            waitUntil(when {
                !overworldOnly -> sweepStart + budget * (2 * index + 1) / (2 * dimensions.size)
                terrainStress -> from + budget * relocation / (count + 1)
                else -> from + overworldRelocationOffset(relocation).toNanos()
            })
            visit(dimension, circuit = 0, relocation = relocation)
        }
        waitUntil(end)
        tick(dimension, forceReceipt = true)
        driver.teleSoakEvent("dwell_completed", mapOf("dimension" to dimension,
            "actual_seconds" to (clock.nanos() - from) / 1e9, "fresh_relocations" to count))
    }
    val cursor = replay?.failedHop
    if (cursor != null) driver.teleSoakEvent("diagnostic_checkpoint", mapOf(
        "source_run_id" to replay.sourceRunId, "dimension" to cursor.dimension,
        "circuit" to cursor.circuit, "acceptance_eligible" to false))
    val first = cursor?.let { dimensions.indexOf(it.dimension) } ?: 0
    check(first >= 0) { "missing diagnostic dwell checkpoint" }
    if (replay?.singleHop == true) {
        val target = requireNotNull(cursor)
        visit(target.dimension, target.circuit)
        visit(target.dimension, target.circuit, relocation = 1)
        driver.ensureConnected()
        driver.heartbeat()
        driver.teleSoakEvent("diagnostic_hop_complete", mapOf("dimension" to target.dimension,
            "acceptance_eligible" to false, "source_run_id" to replay.sourceRunId))
        return
    }
    for (index in first until dimensions.size) dwell(index - first, dimensions[index])
    val elapsed = clock.nanos() - sweepStart
    if (overworldOnly) {
        check(dimensions == listOf("minecraft:overworld")) {
            "Overworld-only Tele Soak must complete its own fresh 10-minute itinerary"
        }
        check(driver.registeredDimensions(::maintainConnection).toSet() == registered.toSet()) {
            "live dimension roster changed during Overworld Tele Soak"
        }
        driver.ensureConnected()
        driver.heartbeat()
        driver.teleSoakEvent("overworld_tele_soak_complete", mapOf("dimension_count" to 1,
            "dwell_seconds" to duration.seconds, "fresh_relocations" to count))
        return
    }
    check(replay != null || elapsed >= budget) { "incomplete 30-minute Tele Soak" }
    check(driver.registeredDimensions(::maintainConnection).toSet() == registered.toSet()) {
        "live dimension roster changed during Tele Soak"
    }
    driver.ensureConnected()
    driver.heartbeat()
    driver.teleSoakEvent(if (replay == null) "tele_soak_complete" else "diagnostic_itinerary_complete",
        mapOf("dimension_count" to dimensions.size, "circuits" to 0, "sweep_seconds" to elapsed / 1e9))
}
