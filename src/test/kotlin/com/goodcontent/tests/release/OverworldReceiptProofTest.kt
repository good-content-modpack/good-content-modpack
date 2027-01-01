package com.goodcontent.tests.release

import com.fasterxml.jackson.databind.JsonNode
import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class OverworldReceiptProofTest {
    private val mapper = jacksonObjectMapper()

    @Test fun nestedResultAndZeroCircuitProofAreTypedAndExplicit() {
        val receipt = """{"scenario_completed":true,"dwell_seconds_per_dimension":600,"circuits":0,
            "registered_dimensions":["minecraft:overworld"],"dimension_results":[{"dimension":"minecraft:overworld",
            "dwell_seconds":610,"completed_circuits":[],"tps_verified":true,"fresh_relocations_verified":true}]}"""
        assertEquals(610.0, overworldReceiptDwell(mapper.readTree(receipt)))
        assertThrows(IllegalArgumentException::class.java) { overworldReceiptDwell(mapper.readTree(receipt.replace("610", "599.9"))) }
        for (bad in listOf(receipt.replace("\"circuits\":0,", ""), receipt.replace("\"circuits\":0", "\"circuits\":\"0\""),
            receipt.replace("\"circuits\":0", "\"circuits\":0.0"), receipt.replace("\"completed_circuits\":[],", ""),
            receipt.replace("\"completed_circuits\":[]", "\"completed_circuits\":0"),
            receipt.replace("\"dimension_results\":[", "\"dimension_results\":{\"0\":").replace("}]}", "}}}"),
            receipt.replace("\"tps_verified\":true", "\"tps_verified\":\"true\""))) {
            assertThrows(IllegalArgumentException::class.java) { overworldReceiptDwell(mapper.readTree(bad)) }
        }
    }

    @Test fun initialTravelRequiresOneJoinedClientBeforeBothTheRosterAndHop() {
        fun row(type: String, second: Int): JsonNode = mapper.valueToTree(mapOf(
            "type" to type, "time" to "2026-01-01T10:00:0${second}Z"))
        val join = row("client_joined", 1)
        val roster = row("dimension_roster", 2)
        val hop = row("hop_started", 3)
        val finish = row("overworld_tele_soak_complete", 9)
        assertEquals(1 to 2, overworldTravelStart(listOf(join, roster, hop, finish)))
        for (bad in listOf(listOf(roster, hop, row("client_joined", 8), finish), listOf(join, hop, roster, finish),
            listOf(join, roster, hop, join, finish), listOf(roster, hop, finish),
            listOf(row("client_joined", 5), roster, hop, finish))) {
            assertThrows(IllegalArgumentException::class.java) { overworldTravelStart(bad) }
        }
    }

    @Test fun relocationDeadlinesAreIndependentOfPreviousStarts() {
        val start = java.time.Instant.parse("2026-01-01T10:00:00Z")
        requireOverworldRelocationDue(start, start.plusSeconds(195), 1)
        requireOverworldRelocationDue(start, start.plusSeconds(360), 2)
        assertThrows(IllegalArgumentException::class.java) { requireOverworldRelocationDue(start, start.plusSeconds(720), 4) }
        for (ordinal in 1..3) {
            val due = start.plusSeconds(180L * ordinal)
            requireOverworldRelocationDue(start, due.minusSeconds(1), ordinal)
            assertThrows(IllegalArgumentException::class.java) {
                requireOverworldRelocationDue(start, due.minusSeconds(1).minusNanos(1), ordinal)
            }
        }
    }

    @Test fun dwellDurationAndRelocationTimestampsMustAgreeWithBothBoundaries() {
        fun event(time: String, dimension: String = "minecraft:overworld", seconds: Double = 1810.0): JsonNode =
            mapper.valueToTree(mapOf("time" to "2026-01-01T$time" + "Z", "dimension" to dimension, "actual_seconds" to seconds))
        val begin = event("10:00:00")
        validateOverworldDwellClock(begin, event("10:10:00", seconds = 600.0), listOf(event("09:59:59")), event("10:10:01"), 600.0)
        assertThrows(IllegalArgumentException::class.java) {
            validateOverworldDwellClock(begin, event("10:09:59", seconds = 599.0), listOf(event("09:59:59")), event("10:10:01"), 599.0)
        }
        val end = event("10:30:10")
        val recoveries = listOf(event("09:59:59"), event("10:15:00"), event("10:29:59"))
        val complete = event("10:30:11")
        validateOverworldDwellClock(begin, end, recoveries, complete, 1810.0)
        assertThrows(IllegalArgumentException::class.java) { validateOverworldDwellClock(begin, end, recoveries, complete, 1830.0) }
        assertThrows(IllegalArgumentException::class.java) {
            validateOverworldDwellClock(begin, event("10:30:10", seconds = 1830.0), recoveries, complete, 1830.0)
        }
        for (unexpected in listOf(event("10:00:00", "minecraft:the_nether") to end,
            begin to event("10:30:10", "minecraft:the_nether"))) {
            assertThrows(IllegalArgumentException::class.java) {
                validateOverworldDwellClock(unexpected.first, unexpected.second, recoveries, complete, 1810.0)
            }
        }
        assertThrows(IllegalArgumentException::class.java) {
            validateOverworldDwellClock(begin, end, recoveries + listOf(event("10:30:12")), complete, 1810.0)
        }
        assertThrows(IllegalArgumentException::class.java) {
            validateOverworldDwellClock(begin, end, listOf(recoveries[0], recoveries[2], recoveries[1]), complete, 1810.0)
        }
    }
}
