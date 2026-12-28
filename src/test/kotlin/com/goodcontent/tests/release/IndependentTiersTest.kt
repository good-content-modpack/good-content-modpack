package com.goodcontent.tests.release

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path

class IndependentTiersTest {
    @TempDir lateinit var dir: Path
    private val all = ReleaseTierSelection.parse("smoke,overworld-tele-soak,tele-soak", 0)

    @Test fun `both soaks run despite smoke failure and all outcomes are attributed`() {
        val visited = mutableListOf<String>()
        val passed = mutableMapOf<String, ValidatedRuntimeReceipt>()
        val failed = mutableMapOf<String, String>()
        val error = assertThrows(IllegalStateException::class.java) {
            runIndependentTiers(all, passed, failed, {}) { tier ->
                visited += tier
                if (tier != "tele-soak") error("failed $tier")
                val bytes = "fixture".toByteArray()
                ValidatedRuntimeReceipt.fromValidatedBytes(Files.write(dir.resolve("receipt"), bytes), bytes)
            }
        }
        assertEquals(all.tiers, visited)
        assertEquals(all.tiers.take(2), failed.keys.toList())
        assertThrows(IllegalArgumentException::class.java) { ReleaseMarkers.result(dir, "run", all, passed, null) }
        ReleaseMarkers.result(dir, "run", all, passed, error.message, failed)
        val result = jacksonObjectMapper().readTree(dir.resolve("release-result.json").toFile())
        assertEquals("failed", result.path("status").asText())
        assertEquals(listOf("failed", "failed", "passed"), all.tiers.map { result.path("tiers").path(it).path("status").asText() })
        assertFalse(Files.exists(dir.resolve("ready.json")))
    }

    @Test fun `drift after a failure blocks subsequent attempts`() {
        val visited = mutableListOf<String>()
        val error = assertThrows(IllegalStateException::class.java) {
            runIndependentTiers(all, mutableMapOf(), mutableMapOf(), { check(visited.isEmpty()) { "changed" } }) {
                visited += it
                error("runner failed")
            }
        }
        assertEquals("changed", error.message)
        assertEquals(listOf("smoke"), visited)
    }

    @Test fun `interruption is not an independent failure`() {
        val failed = mutableMapOf<String, String>()
        assertThrows(InterruptedException::class.java) {
            runIndependentTiers(all, mutableMapOf(), failed, {}) { throw InterruptedException() }
        }
        assertTrue(failed.isEmpty())
    }
}
