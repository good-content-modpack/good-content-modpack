package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Path
import kotlin.io.path.writeText

class TeleSoakProbesTest {
    @TempDir lateinit var output: Path
    private val mapper = jacksonObjectMapper()

    @Test fun actualRegistryRosterNeedsMatchingCompleteSnapshot() {
        fun fixture(ids: List<String>, registered: List<String> = ids, complete: Boolean = true,
                    snapshot: String = "fresh", available: Boolean = true, matching: Boolean = true,
                    registeredCount: Int = registered.size, includeRegistry: Boolean = true) {
            output.resolve("snapshot.json").writeText(mapper.writeValueAsString(mapOf("snapshot_id" to "fresh")))
            val fields = mutableMapOf<String, Any>(
                "schema" to "bc.dimensions.v1", "snapshot_id" to snapshot, "complete" to complete,
                "error_count" to 0, "loaded_dimension_count" to ids.size, "loaded_dimensions" to ids)
            if (includeRegistry) fields += mapOf(
                "registered_dimension_registry" to "minecraft:dimension",
                "registered_dimensions" to registered,
                "registered_dimension_count" to registeredCount,
                "registered_dimension_registry_available" to available,
                "registered_dimension_count_matches_ids" to (registeredCount == registered.size && registered.size == registered.toSet().size),
                "registered_loaded_dimensions_match" to matching,
                "registered_dimensions_loaded" to (registered.toSet().all { it in ids } && registeredCount == registered.size),
                "registered_not_loaded_dimensions" to (registered.toSet() - ids.toSet()).sorted(),
                "loaded_not_registered_dimensions" to (ids.toSet() - registered.toSet()).sorted(),
                "dynamic_loaded_dimensions" to (ids.toSet() - registered.toSet()).sorted())
            output.resolve("dimensions.json").writeText(mapper.writeValueAsString(fields))
        }
        val all = listOf("minecraft:overworld", "minecraft:the_end", "custom:gated")
        fixture(all)
        assertEquals(all, TeleSoakProbes.dimensions(output))
        val withDynamic = all + "ae2:spatial_storage"
        fixture(withDynamic, registered = all, matching = false)
        assertEquals(withDynamic, TeleSoakProbes.dimensions(output))
        fixture(withDynamic, registered = all, matching = false)
        val corrupted = mapper.readTree(output.resolve("dimensions.json").toFile()) as com.fasterxml.jackson.databind.node.ObjectNode
        corrupted.putArray("dynamic_loaded_dimensions")
        output.resolve("dimensions.json").writeText(mapper.writeValueAsString(corrupted))
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(listOf("minecraft:overworld"), registered = all, matching = false)
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(all, includeRegistry = false)
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(all, available = false)
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(all, registeredCount = 2)
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(all, matching = false)
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(all, registered = listOf("minecraft:overworld", "minecraft:the_nether", "custom:gated"))
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(listOf("minecraft:overworld"), complete = false)
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(listOf("minecraft:overworld"), snapshot = "stale")
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(listOf("minecraft:overworld", "minecraft:overworld"))
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        fixture(listOf("custom:gated"))
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
    }

    @Test fun snapshotAndDimensionFieldsAreNeverCoercedIntoProof() {
        val registered = listOf("minecraft:overworld", "test:gated")
        val dynamic = listOf("test:spatial")
        val fields = mapOf(
            "schema" to "bc.dimensions.v1", "snapshot_id" to "run-snapshot", "complete" to true, "error_count" to 0,
            "loaded_dimensions" to registered + dynamic, "loaded_dimension_count" to 3,
            "registered_dimension_registry" to "minecraft:dimension", "registered_dimension_registry_available" to true,
            "registered_dimension_count_matches_ids" to true, "registered_dimensions_loaded" to true,
            "registered_dimensions" to registered, "registered_dimension_count" to 2,
            "registered_not_loaded_dimensions" to emptyList<String>(), "loaded_not_registered_dimensions" to dynamic,
            "dynamic_loaded_dimensions" to dynamic, "registered_loaded_dimensions_match" to false)
        fun write(snapshot: Any?, body: Map<String, Any?>) {
            output.resolve("snapshot.json").writeText(mapper.writeValueAsString(mapOf("snapshot_id" to snapshot)))
            output.resolve("dimensions.json").writeText(mapper.writeValueAsString(body))
        }
        write("run-snapshot", fields)
        assertEquals(registered + dynamic, TeleSoakProbes.dimensions(output))
        write("run-snapshot", fields + mapOf("dynamic_loaded_dimensions" to dynamic + dynamic,
            "loaded_not_registered_dimensions" to dynamic + dynamic))
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        for ((header, body) in listOf(null to (fields + ("snapshot_id" to null)), 10 to (fields + ("snapshot_id" to "10")),
            "run-snapshot" to (fields - "registered_loaded_dimensions_match"),
            "run-snapshot" to (fields + ("registered_loaded_dimensions_match" to null)),
            "run-snapshot" to (fields + ("registered_loaded_dimensions_match" to "false")))) {
            write(header, body)
            assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        }
        for (invalid in listOf(null, "", "not a dimension")) {
            write("run-snapshot", fields + mapOf("registered_dimensions" to listOf("minecraft:overworld", invalid),
                "loaded_dimensions" to listOf("minecraft:overworld", invalid, dynamic.single())))
            assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.dimensions(output) }
        }
    }

    @Test fun lightweightLevelReplyPreservesNewDimensionAndRejectsStaleOrDuplicateReplies() {
        val nonce = "a".repeat(32)
        val text = "[12:00:00] [Server thread/INFO] [minecraft/MinecraftServer]: BC_LEVEL_ROSTER $nonce 2 minecraft:overworld test:added"
        assertEquals(listOf("minecraft:overworld", "test:added"), TeleSoakProbes.levelReply(listOf(text), nonce))
        assertNull(TeleSoakProbes.levelReply(listOf(text), "b".repeat(32)))
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.levelReply(listOf(text, text), nonce) }
        assertThrows(IllegalArgumentException::class.java) {
            TeleSoakProbes.levelReply(listOf(text.replace("test:added", "minecraft:overworld")), nonce)
        }
    }

    @Test fun tpsEvidenceNamesTheRunningServerLoader() {
        fun banner(version: String) = "[15:52:47] [modloading-worker-0/INFO] [ne.mi.co.MinecraftForge/FORGE]: MinecraftForge v$version Initialized"
        for (version in listOf("47.4.22", "47.4.29")) {
            assertEquals("Forge $version /forge tps Overall Mean TPS",
                TeleSoakProbes.forgeTpsSource("--fml.forgeVersion, 47.4.13\n${banner(version)}\r\nDone"))
        }
        val fullLogger = banner("47.4.29").replace("ne.mi.co.MinecraftForge/FORGE", "net.minecraftforge.common.MinecraftForge")
        assertEquals("Forge 47.4.29 /forge tps Overall Mean TPS", TeleSoakProbes.forgeTpsSource(fullLogger))
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.forgeTpsSource("--fml.forgeVersion, 47.4.22") }
        assertThrows(IllegalArgumentException::class.java) {
            TeleSoakProbes.forgeTpsSource("[15:53:12] [Server thread/INFO] [minecraft/MinecraftServer]: <player> ${banner("47.4.22")}")
        }
        assertThrows(IllegalArgumentException::class.java) {
            TeleSoakProbes.forgeTpsSource(banner("47.4.22") + "\n" + banner("47.4.29"))
        }
    }

    @Test fun measuredOverallTpsNeverFallsBackToFictionalTwenty() {
        val message = "Overall: Mean tick time: 52.391 ms. Mean TPS: 19.087"
        val prefix = "[12:00:01] [Server thread/INFO] [minecraft/MinecraftServer]: "
        val chat = prefix + "<SmokeClient> $message"
        assertEquals(19.087, TeleSoakProbes.overallTps("[Server thread/INFO]: $message"))
        assertEquals(19.087, TeleSoakProbes.overallTps("$chat\n$prefix$message"))
        assertNull(TeleSoakProbes.overallTpsOrNull(chat))
        assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.overallTps("/forge tps launched but timed out") }
        for (bad in listOf("$prefix$message\n$prefix$message", "$prefix$message extra", chat,
            "$prefix$message".replace("19.087", "200.0"), "$prefix$message".replace("19.087", "NaN"))) {
            assertThrows(IllegalArgumentException::class.java) { TeleSoakProbes.overallTps(bad) }
        }
    }
}
