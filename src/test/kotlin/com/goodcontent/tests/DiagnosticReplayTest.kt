package com.goodcontent.tests

import com.fasterxml.jackson.databind.node.ObjectNode
import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path

class DiagnosticReplayTest {
    @TempDir lateinit var root: Path

    private val mapper = jacksonObjectMapper()
    private val hash = "a".repeat(64)
    private val candidates = """{"client":"client.zip","server":"server.zip","client_sha256":"$hash","server_sha256":"$hash"}"""
    private val wallEvents = listOf(
        """{"time":"2026-01-01T00:00:00Z","type":"session_started","tier":"tele-soak","candidates":$candidates}""",
        """{"time":"2026-01-01T00:00:00Z","type":"prepared","requested_connected_seconds":120}""",
        """{"time":"2026-01-01T00:00:01Z","type":"connected_interval_started"}""",
        """{"time":"2026-01-01T00:00:50Z","type":"heartbeat"}""",
        """{"time":"2026-01-01T00:00:51Z","type":"dimension_roster","dimensions":["minecraft:overworld","minecraft:the_end"]}""",
        """{"time":"2026-01-01T00:00:52Z","type":"hop_started","dimension":"minecraft:the_end","circuit":0}""",
        """{"time":"2026-01-01T00:00:53Z","type":"session_finished","success":false,"diagnostic_complete":false,"failure":"failed"}""",
    )

    private fun failedSource(events: List<String> = wallEvents, diagnostic: Boolean = false, edit: (ObjectNode) -> Unit = {}): Path {
        val evidence = root.resolve("generated/test-evidence/old/tele-soak${if (diagnostic) "-diagnostic" else ""}")
        Files.createDirectories(evidence)
        val raw = Files.writeString(evidence.resolve("events.jsonl"), events.joinToString("\n", postfix = "\n"))
        val doc = mapper.readTree("""{"schema":"bc.session_run.v2","run_id":"old","tier":"tele-soak","status":"failed",
            "candidates":$candidates,"diagnostic":$diagnostic,"acceptance_eligible":${!diagnostic},"events_sha256":"${Hashes.sha256(raw)}"}""") as ObjectNode
        edit(doc)
        return evidence.resolve("run.json").also { mapper.writeValue(it.toFile(), doc) }
    }

    @Test fun failedHopRemainsReplayableWithoutHistoricalTiming() {
        for (events in listOf(wallEvents, wallEvents - wallEvents.subList(1, 4).toSet(),
            wallEvents.map { it.replace("2026-01-01T00:00:50Z", "not-a-clock") })) {
            val replay = loadDiagnosticReplay(root, SessionTier.TELE_SOAK, failedSource(events))
            assertEquals(HopCursor("minecraft:the_end", 0), replay.failedHop)
            assertEquals(0L, replay.remainingSeconds(SessionRequest(SessionTier.TELE_SOAK)))
            assertEquals(hash, replay.sourceCandidates["client_sha256"])
        }
        assertThrows(IllegalArgumentException::class.java) {
            loadDiagnosticReplay(root, SessionTier.TELE_SOAK, failedSource { it.put("status", "passed") })
        }
    }

    @Test fun rawDigestRequiredForAQualifiedTierAndWhenClaimedByADiagnostic() {
        fun replay(path: Path) = loadDiagnosticReplay(root, SessionTier.TELE_SOAK, path)
        assertThrows(IllegalArgumentException::class.java) { replay(failedSource { it.remove("events_sha256") }) }
        assertThrows(IllegalArgumentException::class.java) { replay(failedSource { it.put("events_sha256", "") }) }
        assertThrows(IllegalArgumentException::class.java) { replay(failedSource { it.put("events_sha256", "b".repeat(64)) }) }
        assertThrows(IllegalArgumentException::class.java) { replay(failedSource(diagnostic = true) { it.putNull("events_sha256") }) }
        assertEquals("old", replay(failedSource(diagnostic = true) { it.remove("events_sha256") }).sourceRunId)
    }

    @Test fun linkedEventsOutsideTheRetainedRunCannotSupplyEvenMatchingBytes() {
        val run = failedSource(diagnostic = true) { it.remove("events_sha256") }
        val events = run.resolveSibling("events.jsonl")
        val outside = root.resolve("outside-events.jsonl")
        Files.move(events, outside)
        Files.createSymbolicLink(events, outside)
        val error = assertThrows(IllegalArgumentException::class.java) { loadDiagnosticReplay(root, SessionTier.TELE_SOAK, run) }
        assertTrue(error.message!!.contains("unlinked raw events"))
    }

    @Test fun rejectForgedOrAmbiguousTerminalFailureAndNonzeroCircuit() {
        for (events in listOf(
            wallEvents + wallEvents.last(), wallEvents + wallEvents[2],
            wallEvents.dropLast(1) + wallEvents.last().replace("\"success\":false", "\"success\":\"false\""),
            wallEvents.dropLast(1) + wallEvents.last().replace("\"diagnostic_complete\":false", "\"diagnostic_complete\":true"),
            wallEvents.map { it.replace("\"circuit\":0", "\"circuit\":2") },
            wallEvents.map { it.replace("client.zip", "different.zip") },
        )) {
            assertThrows(IllegalArgumentException::class.java) { loadDiagnosticReplay(root, SessionTier.TELE_SOAK, failedSource(events)) }
        }
        assertThrows(IllegalArgumentException::class.java) {
            loadDiagnosticReplay(root, SessionTier.TELE_SOAK, failedSource { it.put("run_id", "other") })
        }
    }

    @Test fun diagnosticCompletionIsNeverAnAcceptanceReceipt() {
        val pair = CandidatePair(root, root.resolve("client.zip"), root.resolve("server.zip"),
            "a".repeat(64), "b".repeat(64))
        val evidence = SessionEvidence(root, "diagnostic-test", "tele-soak", pair, diagnostic = true)
        evidence.event("diagnostic_itinerary_complete", mapOf("circuits" to 3))
        evidence.finish(null)
        val receipt = com.fasterxml.jackson.module.kotlin.jacksonObjectMapper()
            .readTree(evidence.directory.resolve("run.json").toFile())
        assertEquals("diagnostic", receipt.path("status").asText())
        assertFalse(receipt.path("acceptance_eligible").asBoolean(true))
        assertFalse(receipt.path("scenario_completed").asBoolean(false))
        assertEquals("tele-soak-diagnostic", evidence.directory.fileName.toString())
    }

    @Test fun diagnosticSmokeCannotBorrowCompletedHistoricalSoakTime() {
        val replay = DiagnosticReplay("old", Path.of("old/run.json"), emptyMap(), null, null)
        assertEquals(0, replay.remainingSeconds(SessionRequest(SessionTier.SMOKE)))
        assertThrows(IllegalArgumentException::class.java) { SessionRequest(SessionTier.OVERWORLD_TELE_SOAK, 60) }
    }
}
