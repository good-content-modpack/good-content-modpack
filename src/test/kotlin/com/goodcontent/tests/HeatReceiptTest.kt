package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path
import java.security.MessageDigest
import java.util.HexFormat

class HeatReceiptTest {
    @TempDir lateinit var work: Path
    private val mapper = jacksonObjectMapper()

    @Test fun timeEndpointsAndSamplesAreExactMonotonicAndRepresentable() {
        fun trace(start: String = "0", end: String = "30", ticks: String = "8,8,30") = mapper.readTree(
            """{"start":$start,"end":$end,"samples":[${ticks.split(',').filter(String::isNotEmpty).joinToString(",") { "{\"tick\":$it}" }}]}"""
        )
        assertEquals(listOf(8L, 8L, 30L), HeatReceipt.verifyTicks(trace(), 28))
        for (bad in listOf(trace(start = "-9223372036854775808"), trace(end = "9223372036854775808"),
            trace(start = "30", end = "1"), trace(ticks = "9,8,30"), trace(ticks = "9223372036854775808,30"),
            trace(ticks = "8.0,30"), trace(ticks = ""))) {
            assertThrows(IllegalArgumentException::class.java) { HeatReceipt.verifyTicks(bad, 1) }
        }
    }

    @Test fun reconnectHasItsOwnLedgerAndMeasuredWarmupAndUnloadIntervals() {
        fun trace(beforePipe: Int = 100, reconnect: Int = 81, after: Int = 89) = mapper.readTree(
            """[{"tick":1},{"tick":20},{"tick":21},{"tick":$reconnect,"source":280,"pipe":$beforePipe,"sink":100},
                {"tick":$after,"source":270,"pipe":105,"sink":105}]"""
        )
        fun verify(id: String, input: com.fasterxml.jackson.databind.JsonNode) = HeatReceipt.verifyPersistence(id, input,
            input.map { HeatReceipt.exactLong(it, "tick") })
        verify("chunk_reload", trace())
        for (bad in listOf(trace(beforePipe = 101), trace(reconnect = 80, after = 89), trace(after = 81))) {
            assertThrows(IllegalArgumentException::class.java) { verify("chunk_reload", bad) }
        }
        fun restart(after: Int) = mapper.readTree(
            """[{"tick":20,"source":280,"pipe":100,"sink":100},{"tick":$after,"source":270,"pipe":105,"sink":105}]"""
        )
        verify("restart", restart(28))
        assertThrows(IllegalArgumentException::class.java) { verify("restart", restart(27)) }
    }

    @Test fun seedAndModVersionsAreTypedInBothPhases() {
        for (phase in listOf("qualify", "restore")) {
            fun report(seed: String = "424242", version: String = "\"1.0\"") = mapper.readTree(
                """{"phase":"$phase","seed":$seed,"mods":{"heat_pipes":$version}}"""
            )
            assertEquals("1.0", HeatReceipt.mods(report(), phase, setOf("heat_pipes")).path("heat_pipes").textValue())
            for (bad in listOf(report(seed = "\"424242\""), report(seed = "424242.2"), report(version = "null"),
                report(version = "true"), report(version = "1"), report(version = "\" \""))) {
                assertThrows(IllegalArgumentException::class.java) { HeatReceipt.mods(bad, phase, setOf("heat_pipes")) }
            }
        }
    }

    @Test fun retainedCopyIsHashedAndParsedEvenWhenLiveReportChanges() {
        val original = work.resolve("original.json")
        val before = """{"seed":424242}""".toByteArray()
        Files.write(original, before)
        val retained = Files.copy(original, work.resolve("retained.json"))
        Files.writeString(original, """{"seed":0}""")
        val parsed = HeatReceipt.readRetained(retained, mapper)
        assertEquals(424242L, HeatReceipt.exactLong(parsed.data, "seed"))
        assertEquals(HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(before)), parsed.sha256)
    }
}
