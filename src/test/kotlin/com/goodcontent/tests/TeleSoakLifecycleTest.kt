package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import java.time.Duration

class TeleSoakLifecycleTest {
    private class Clock : SessionClock {
        var now = 0L
        override fun nanos() = now
        override fun sleep(duration: Duration) { now += duration.toNanos() }
    }

    private class Driver(val clock: Clock, val dimensions: MutableList<String> = mutableListOf(
        "minecraft:overworld", "minecraft:the_nether", "test:third")) : TeleSoakDriver {
        var current = "minecraft:overworld"
        var connection = true
        var serverStarts = 0
        var clientJoins = 0
        var heartbeats = 0
        var saves = 0
        var teleports = 0
        private var dwellStart = 0L
        val moveOffsets = mutableListOf<Long>()
        val prepared = mutableSetOf<String>()
        val positionIndex = mutableMapOf<String, Int>()
        var failTpsIn: String? = null
        var tpsProbeLatency = Duration.ZERO
        var rosterProbeLatency = Duration.ZERO
        var finalRosterExtra: String? = null
        private var rosterReads = 0
        var arrivalProbeLatency = Duration.ZERO
        var arrivalHeartbeats = 0
        var currentProbeCount = 0
        val events = mutableListOf<Pair<String, Map<String, Any>>>()
        override fun startServer() { serverStarts++ }
        override fun awaitServerReady() { clock.now += Duration.ofMinutes(3).toNanos() }
        override fun startClients(heatPhase: String?) { assertNull(heatPhase); assertEquals(1, serverStarts) }
        override fun awaitClientJoined() { clientJoins++; clock.now += Duration.ofMinutes(2).toNanos() }
        override fun heartbeat() { ensureConnected(); heartbeats++ }
        override fun ensureConnected() { check(connection) { "disconnected" } }
        override fun disconnectClient() { ensureConnected(); connection = false }
        override fun saveAndStopServer() { saves++ }
        override fun validate() { check(saves == 1) }
        override fun registeredDimensions(progress: () -> Unit): List<String> {
            repeat(rosterProbeLatency.seconds.toInt()) {
                clock.sleep(Duration.ofSeconds(1))
                progress()
            }
            return dimensions.toList() + if (++rosterReads > 1) listOfNotNull(finalRosterExtra) else emptyList()
        }
        override fun prepareLanding(dimension: String, progress: () -> Unit) {
            progress()
            check(prepared.add(dimension))
        }
        override fun heartbeatDuringArrival(deadline: ProbeDeadline) { deadline.requireOpen("mock arrival heartbeat"); arrivalHeartbeats++; heartbeat() }
        override fun heartbeatInDimension(dimension: String, deadline: ProbeDeadline?) {
            deadline?.requireOpen("mock stable heartbeat")
            check(current == dimension) { "player moved before qualified marker" }
            heartbeat()
        }
        override fun teleportTo(dimension: String, deadline: ProbeDeadline) {
            ensureConnected(); check(dimension in prepared); current = dimension; teleports++
        }
        override fun verifyArrival(dimension: String, deadline: ProbeDeadline, progress: (ProbeDeadline) -> Unit) {
            check(current == dimension)
            repeat(arrivalProbeLatency.seconds.toInt()) {
                clock.sleep(Duration.ofSeconds(1))
                progress(deadline)
            }
            progress(deadline)
            val index = (positionIndex[dimension] ?: 0) + 1
            positionIndex[dimension] = index
            val x = 10000.5 * index
            teleSoakEvent("landing_verified", mapOf("dimension" to dimension, "x" to x, "z" to 0.5,
                "chunk_x" to kotlin.math.floor(x / 16).toInt(), "chunk_z" to 0, "novel_chunk" to true,
                "route" to "remote_ungenerated_chunk"))
        }
        override fun ensureInDimension(dimension: String, deadline: ProbeDeadline?) { check(current == dimension) }
        override fun currentTps(deadline: ProbeDeadline): Double {
            deadline.requireOpen("mock TPS probe")
            currentProbeCount++
            clock.now += tpsProbeLatency.toNanos()
            return if (current == failTpsIn) 18.9 else 19.8
        }
        override fun teleSoakEvent(name: String, fields: Map<String, Any>) {
            if (name == "dwell_started") dwellStart = clock.now
            if (name == "relocation_started") moveOffsets += clock.now - dwellStart
            events += name to fields
        }
    }

    @Test fun thirtyMinuteSweepCoversEachDimensionInOneClientLifecycle() {
        val clock = Clock(); val driver = Driver(clock)
        runLifecycle(SessionRequest(SessionTier.TELE_SOAK), driver, clock)
        assertEquals(1, driver.serverStarts)
        assertEquals(1, driver.clientJoins)
        assertEquals(1, driver.saves)
        assertEquals(6, driver.teleports, "one arrival and one remote relocation per dimension")
        assertEquals(driver.dimensions.toSet(), driver.prepared)
        assertTrue(driver.heartbeats >= 1800 / 12, "retain heartbeat cadence across the entire sweep")
        assertFalse(driver.connection)
        val dwells = driver.events.filter { it.first == "dwell_completed" }
        assertEquals(driver.dimensions.toSet(), dwells.map { it.second.getValue("dimension") }.toSet())
        assertTrue(dwells.all { (it.second.getValue("actual_seconds") as Double) >= 30.0 })
        assertEquals(1800.0, driver.events.single { it.first == "tele_soak_complete" }.second["sweep_seconds"])
        assertEquals(3, driver.events.count { it.first == "tps_stable" })
        assertEquals(3, driver.events.count { it.first == "relocation_tps_stable" })
        assertFalse(driver.events.any { it.first.startsWith("circuit_") })
        assertTrue(driver.events.filter { it.first == "tps_sample" }.all { (it.second.getValue("tps") as Double) >= 19.0 })
    }

    @Test fun healthyRecoveryUsesElapsedTimeEvenWhenTheMonotonicClockIsNegative() {
        val clock = Clock().apply { now = -Duration.ofHours(1).toNanos() }
        val driver = Driver(clock)
        runTeleSoak(driver, clock)
        assertTrue(clock.now < 0)
        assertEquals(driver.dimensions.size, driver.events.count { it.first == "tps_stable" })
        assertTrue(driver.events.any { it.first == "tele_soak_complete" })
    }

    @Test fun finalNativeRosterRejectsAnExtraLoadedLevel() {
        val clock = Clock()
        val driver = Driver(clock).apply { finalRosterExtra = "test:appeared" }
        val failure = assertThrows(IllegalStateException::class.java) { runTeleSoak(driver, clock) }
        assertTrue(failure.message!!.contains("roster changed"))
        assertFalse(driver.events.any { it.first == "tele_soak_complete" })
    }

    @Test fun sweepPacesSmallRostersButNeverSkipsRecoveryWhenBehind() {
        for (count in listOf(8, 16, 32)) {
            val clock = Clock()
            val roster = mutableListOf("minecraft:overworld")
            (1 until count).forEach { roster += "test:world_$it" }
            val driver = Driver(clock, roster)
            runTeleSoak(driver, clock)
            assertEquals(count * 2, driver.teleports)
            assertEquals(roster.sortedDescending(), driver.events.filter { it.first == "relocation_tps_stable" }
                .map { it.second.getValue("dimension") })
            val elapsed = driver.events.single { it.first == "tele_soak_complete" }.second["sweep_seconds"] as Double
            assertEquals(maxOf(1800.0, count * 60.0), elapsed)
            // With 16 dimensions the first recovery takes 30 s of each 56.25 s half-slot.
            if (count == 16) assertEquals(List(16) { 26_250_000_000L }, driver.moveOffsets)
        }
    }

    @Test fun blacklistedDimensionsAreExcludedWithoutLosingTheLiveRegistryCheck() {
        val clock = Clock()
        val driver = Driver(clock, mutableListOf("minecraft:overworld", "minecraft:the_nether",
            "minecraft:the_end", "rats:ratlantis", "ae2:spatial_storage"))
        runTeleSoak(driver, clock)
        assertEquals(setOf("minecraft:overworld", "minecraft:the_nether"), driver.prepared)
        assertEquals(4, driver.teleports)
        val roster = driver.events.single { it.first == "dimension_roster" }.second
        assertEquals(setOf("minecraft:the_end", "rats:ratlantis", "ae2:spatial_storage"),
            (roster["excluded_dimensions"] as List<*>).toSet())
        assertEquals(driver.dimensions.toSet(), (roster["registered_dimensions"] as List<*>).toSet())
        assertTrue(driver.events.none { (type, fields) ->
            type == "landing_verified" && fields["dimension"] in TELE_SOAK_DIMENSION_BLACKLIST
        })
    }

    @Test fun slowDwellTickCrossingScheduledRelocationNeverSleepsNegativeTime() {
        val clock = Clock(); val driver = Driver(clock)
        val delayed = object : TeleSoakDriver by driver {
            override fun ensureInDimension(dimension: String, deadline: ProbeDeadline?) {
                driver.ensureInDimension(dimension, deadline)
                if (driver.events.lastOrNull()?.first == "dwell_started") {
                    clock.now += Duration.ofSeconds(31).toNanos()
                }
            }
        }
        runTeleSoak(delayed, clock)
        assertEquals(3, driver.events.count { it.first == "dwell_completed" })
    }

    @Test fun overworldTenMinutesAreIndependentOfFullDimensionSweep() {
        val clock = Clock(); val driver = Driver(clock)
        runLifecycle(SessionRequest(SessionTier.OVERWORLD_TELE_SOAK), driver, clock)
        assertEquals(1, driver.serverStarts)
        assertEquals(1, driver.clientJoins)
        assertEquals(1, driver.saves)
        assertFalse(driver.connection)
        assertEquals(setOf("minecraft:overworld"), driver.prepared)
        assertEquals(4, driver.teleports)
        assertEquals(listOf(3L, 6L, 9L).map { Duration.ofMinutes(it).toNanos() }, driver.moveOffsets)
        assertEquals(0, driver.events.count { it.first == "circuit_completed" })
        assertEquals(600L, driver.events.single { it.first == "dwell_started" }.second["required_seconds"])
        assertEquals(600.0, driver.events.single { it.first == "dwell_completed" }.second["actual_seconds"])
        assertEquals(3, driver.events.count { it.first == "relocation_tps_stable" })
        assertEquals(1, driver.events.count { it.first == "overworld_tele_soak_complete" })
    }

    @Test fun overworldStressKeepsTenMovesButCannotSatisfyQualification() {
        val clock = Clock(); val driver = Driver(clock)
        runLifecycle(SessionRequest(SessionTier.OVERWORLD_TELE_SOAK, stressSeed = 7), driver, clock)
        assertEquals(11, driver.teleports)
        assertEquals((1..10).map { 600_000_000_000L * it / 11 }, driver.moveOffsets)
        assertEquals(10, driver.events.count { it.first == "relocation_tps_stable" })
        assertEquals(10, driver.events.single { it.first == "overworld_tele_soak_complete" }.second["fresh_relocations"])
        val receipt = TeleSoakReceipt(overworldOnly = true)
        assertThrows(IllegalStateException::class.java) {
            driver.events.forEach { (name, fields) -> receipt.record(name, fields) }
        }
    }

    @Test fun nonzeroDiagnosticCircuitIsRejectedBeforeAnyPreparation() {
        val clock = Clock(); val driver = Driver(clock)
        val roster = driver.dimensions.sortedDescending()
        val replay = DiagnosticReplay("failed-run", java.nio.file.Path.of("failed/run.json"), emptyMap(),
            roster, HopCursor(roster[1], 2))
        assertThrows(IllegalArgumentException::class.java) { runTeleSoak(driver, clock, replay) }
        assertTrue(driver.prepared.isEmpty())
        assertTrue(driver.events.isEmpty())
    }

    @Test fun boundedDiagnosticVisitsOnlyTheRecordedHopAndOneFreshRelocation() {
        val clock = Clock(); val driver = Driver(clock)
        val roster = driver.dimensions.sortedDescending()
        val replay = DiagnosticReplay("failure", java.nio.file.Path.of("run.json"), emptyMap(),
            roster, HopCursor(roster[1], 0), singleHop = true)
        runTeleSoak(driver, clock, replay)
        assertEquals(2, driver.teleports)
        assertEquals(1, driver.events.count { it.first == "diagnostic_hop_complete" })
        assertEquals(0, driver.events.count { it.first == "tele_soak_complete" || it.first == "dwell_completed" })
        assertEquals(1, driver.events.count { it.first == "relocation_tps_stable" })
    }

    @Test fun diagnosticReplaySkipsPriorWorkButNeverEmitsAcceptanceCompletion() {
        val clock = Clock(); val driver = Driver(clock)
        val roster = driver.dimensions.sortedDescending()
        val replay = DiagnosticReplay("failed-run", java.nio.file.Path.of("failed/run.json"), emptyMap(),
            roster, HopCursor(roster[1], 0))
        runTeleSoak(driver, clock, replay)
        assertEquals(roster.toSet(), driver.prepared, "fresh fixture still prepares the live complete roster")
        assertEquals(2, driver.events.count { it.first == "dwell_completed" })
        assertEquals(4, driver.teleports, "replay failed hop and one relocation per remaining visit")
        assertEquals(0, driver.events.count { it.first == "tele_soak_complete" || it.first == "circuit_completed" })
        assertEquals(1, driver.events.count { it.first == "diagnostic_itinerary_complete" })
        assertEquals(1, driver.events.count { it.first == "diagnostic_itinerary_complete" })
        assertThrows(IllegalArgumentException::class.java) {
            runTeleSoak(Driver(Clock()), Clock(), replay.copy(roster = listOf("minecraft:overworld")))
        }
    }

    @Test fun unstableTpsCannotBeCountedTowardDwellOrRelease() {
        val clock = Clock(); val driver = Driver(clock).apply { failTpsIn = "minecraft:the_nether" }
        val failure = assertThrows(IllegalStateException::class.java) { runTeleSoak(driver, clock) }
        assertTrue(failure.message!!.contains("failed to recover"))
        assertFalse(driver.events.any { it.first == "tele_soak_complete" })
        assertFalse(driver.events.any { it.first == "dwell_completed" && it.second["dimension"] == "minecraft:the_nether" })
    }

    @Test fun slowRegistryDiscoveryKeepsOneClientResponsiveBeforeDwell() {
        val clock = Clock(); val driver = Driver(clock).apply { rosterProbeLatency = Duration.ofSeconds(31) }
        runTeleSoak(driver, clock)
        assertTrue(driver.heartbeats >= 4, "live registry probes must service connection heartbeats")
        assertEquals(1, driver.events.count { it.first == "dimension_roster" })
    }

    @Test fun delayedArrivalServicesCurrentClientBeforeDwell() {
        val clock = Clock()
        val driver = Driver(clock).apply { arrivalProbeLatency = Duration.ofSeconds(25) }
        runTeleSoak(driver, clock)
        assertTrue(driver.arrivalHeartbeats >= 2)
        assertTrue(driver.events.any { it.first == "dwell_completed" })
    }

    @Test fun hopBudgetStartsBeforeArrivalAndCannotBeExtendedByATpsResponse() {
        val clock = Clock()
        val driver = Driver(clock).apply { arrivalProbeLatency = Duration.ofSeconds(121) }
        assertThrows(IllegalStateException::class.java) { runTeleSoak(driver, clock) }
        assertEquals(0, driver.currentProbeCount)
        assertEquals(0, driver.events.count { it.first == "arrival_verified" })

        val slowClock = Clock()
        val slow = Driver(slowClock).apply {
            arrivalProbeLatency = Duration.ofSeconds(115)
            tpsProbeLatency = Duration.ofSeconds(6)
        }
        assertThrows(IllegalStateException::class.java) { runTeleSoak(slow, slowClock) }
        assertEquals(1, slow.currentProbeCount)
        assertFalse(slow.events.any { it.first == "tps_sample" || it.first == "dwell_completed" })
    }

    @Test fun lateRefreshCannotRenewAnExpiredDimensionReceipt() {
        val clock = Clock()
        val previous = ProbeDeadline(clock::nanos, Duration.ofSeconds(30).toNanos())
        val console = ProbeDeadline(clock::nanos, Duration.ofSeconds(60).toNanos())
        val receipt = console.earlier(previous)
        clock.sleep(Duration.ofMillis(29_900))
        assertEquals(Duration.ofMillis(100), receipt.requireOpen("receipt"))
        clock.sleep(Duration.ofMillis(101))
        assertThrows(IllegalStateException::class.java) { receipt.requireOpen("receipt") }
        assertTrue(console.requireOpen("console") > Duration.ZERO)
    }

    @Test fun finalDwellNeedsAFreshDimensionQualifiedMarkerEvenBetweenCadenceTicks() {
        val clock = Clock()
        val driver = Driver(clock, mutableListOf("minecraft:overworld")).apply { rosterProbeLatency = Duration.ofSeconds(1) }
        val drifted = object : TeleSoakDriver by driver {
            override fun heartbeatInDimension(dimension: String, deadline: ProbeDeadline?) {
                if (clock.nanos() >= Duration.ofSeconds(1801).toNanos()) driver.current = "test:unsolicited_move"
                driver.heartbeatInDimension(dimension, deadline)
            }
        }
        assertThrows(IllegalStateException::class.java) { runTeleSoak(drifted, clock) }
        assertFalse(driver.events.any { it.first == "dwell_completed" || it.first == "tele_soak_complete" })
    }

    @Test fun delayedProbesCannotMasqueradeAsThirtyContinuousGoodSeconds() {
        val clock = Clock(); val driver = Driver(clock).apply { tpsProbeLatency = Duration.ofSeconds(3) }
        assertThrows(IllegalStateException::class.java) { runTeleSoak(driver, clock) }
        assertFalse(driver.events.any { it.first == "tps_stable" })
        assertFalse(driver.events.any { it.first == "dwell_completed" })
    }

    @Test fun aChangedOrIncompleteRosterFailsClosed() {
        val clock = Clock()
        assertThrows(IllegalArgumentException::class.java) {
            runTeleSoak(Driver(clock, mutableListOf("minecraft:overworld", "minecraft:overworld")), clock)
        }
        // Reject missing Overworld rather than silently interpreting a partial registry as complete.
        assertThrows(IllegalArgumentException::class.java) {
            runTeleSoak(Driver(Clock(), mutableListOf("minecraft:the_end")), Clock())
        }
    }

    @Test fun nativeFontLandingCannotBypassMeasuredDistance() {
        val receipt = TeleSoakReceipt()
        fun landing(x: Double, chunk: Int) = mapOf("dimension" to "the_bumblezone:the_bumblezone", "x" to x, "z" to 0.5,
            "chunk_x" to chunk, "chunk_z" to 0, "route" to "native_font", "novel_chunk" to true)
        receipt.record("landing_verified", landing(0.5, 0))
        assertThrows(IllegalStateException::class.java) { receipt.record("landing_verified", landing(16.5, 1)) }
        assertThrows(IllegalStateException::class.java) { receipt.record("landing_verified", landing(9_999.5, 624)) }
        receipt.record("landing_verified", landing(10_000.5, 625))
    }

    @Test fun neitherProfileCanIgnoreExtraEvidenceOutsideItsItinerary() {
        for (overworld in listOf(false, true)) {
            val clock = Clock()
            val driver = Driver(clock)
            runTeleSoak(driver, clock, overworldOnly = overworld)
            val stray = mapOf("dimension" to "test:off_roster", "x" to 16.5, "z" to 0.5, "chunk_x" to 1,
                "chunk_z" to 0, "circuit" to 0, "novel_chunk" to true, "route" to "remote_ungenerated_chunk",
                "actual_seconds" to 30.0, "relocation" to 1)
            for (type in listOf("landing_verified", "tps_stable", "relocation_tps_stable", "dwell_completed")) {
                val receipt = TeleSoakReceipt(overworld)
                driver.events.forEach { (event, fields) -> receipt.record(event, fields) }
                assertEquals(true, receipt.result(true)["scenario_completed"])
                receipt.record(type, stray)
                assertEquals(false, receipt.result(true)["scenario_completed"], "out-of-roster $type in overworldOnly=$overworld")
            }
        }
    }

    @Test fun receiptCannotPromoteIncompleteOrFailedEvidence() {
        val clock = Clock(); val driver = Driver(clock)
        val receipt = TeleSoakReceipt()
        val observed = object : TeleSoakDriver by driver {
            override fun verifyArrival(dimension: String, deadline: ProbeDeadline, progress: (ProbeDeadline) -> Unit) {
                val before = driver.events.size
                driver.verifyArrival(dimension, deadline, progress)
                driver.events.drop(before).filter { it.first == "landing_verified" }.forEach { (name, fields) ->
                    receipt.record(name, fields)
                }
            }
            override fun teleSoakEvent(name: String, fields: Map<String, Any>) {
                receipt.record(name, fields)
                driver.teleSoakEvent(name, fields)
            }
        }
        runTeleSoak(observed, clock)
        assertEquals(true, receipt.result(true)["scenario_completed"])
        assertEquals(false, receipt.result(false)["scenario_completed"])
        assertEquals(3, (receipt.result(true)["dimension_results"] as List<*>).size)
        assertEquals(false, TeleSoakReceipt().result(true)["scenario_completed"])
        val short = TeleSoakReceipt()
        val missing = TeleSoakReceipt()
        driver.events.forEach { (name, fields) ->
            short.record(name, if (name == "tele_soak_complete") fields + ("sweep_seconds" to 1799.9) else fields)
            if (name != "relocation_tps_stable" || fields["dimension"] != "minecraft:overworld") missing.record(name, fields)
        }
        assertEquals(false, short.result(true)["scenario_completed"])
        assertEquals(false, missing.result(true)["scenario_completed"])
        val hourClock = Clock(); val hourDriver = Driver(hourClock)
        val hourReceipt = TeleSoakReceipt(overworldOnly = true)
        val observedHour = object : TeleSoakDriver by hourDriver {
            override fun verifyArrival(dimension: String, deadline: ProbeDeadline, progress: (ProbeDeadline) -> Unit) {
                val before = hourDriver.events.size
                hourDriver.verifyArrival(dimension, deadline, progress)
                hourDriver.events.drop(before).filter { it.first == "landing_verified" }.forEach { (name, fields) ->
                    hourReceipt.record(name, fields)
                }
            }
            override fun teleSoakEvent(name: String, fields: Map<String, Any>) {
                hourReceipt.record(name, fields)
                hourDriver.teleSoakEvent(name, fields)
            }
        }
        runTeleSoak(observedHour, hourClock, overworldOnly = true)
        assertEquals(true, hourReceipt.result(true)["scenario_completed"])
        assertEquals(false, hourReceipt.result(false)["scenario_completed"])
        assertEquals(600, hourReceipt.result(true)["dwell_seconds_per_dimension"])
        assertEquals(0, hourReceipt.result(true)["circuits"])
        val incomplete = TeleSoakReceipt(overworldOnly = true)
        hourDriver.events.filterNot { (name, fields) ->
            name == "relocation_tps_stable" && fields["relocation"] == 3
        }.forEach { (name, fields) -> incomplete.record(name, fields) }
        assertEquals(false, incomplete.result(true)["scenario_completed"],
            "two of three successful recoveries cannot promote a ten-minute receipt")
    }

    @Test fun lostPlayerDuringSweepCannotPassOrReconnect() {
        val clock = Clock(); val driver = Driver(clock)
        val base = object : TeleSoakDriver by driver {
            override fun teleportTo(dimension: String, deadline: ProbeDeadline) {
                driver.teleportTo(dimension, deadline)
                if (driver.teleports == 4) driver.connection = false
            }
        }
        assertThrows(IllegalStateException::class.java) { runTeleSoak(base, clock) }
        assertFalse(driver.events.any { it.first == "tele_soak_complete" })
        assertEquals(0, driver.clientJoins, "a protocol failure must not reconnect the client")
    }
}
