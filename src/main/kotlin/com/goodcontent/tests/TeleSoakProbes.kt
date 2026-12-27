package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.nio.file.Files
import java.nio.file.Path

/** Parse fresh, actual Forge/diagnostics output; missing or partial probes are failures, never default 20 TPS. */
internal object TeleSoakProbes {
    private val mapper = jacksonObjectMapper()
    private val dimensionId = Regex("[a-z0-9_.-]+:[a-z0-9_./-]+")
    private val tpsLine = Regex("Overall: Mean tick time: ([0-9]+(?:\\.[0-9]+)?) ms\\. Mean TPS: ([0-9]+(?:\\.[0-9]+)?)")
    private val serverReply = Regex("""^(?:\[\d{2}:\d{2}:\d{2}(?:\.\d+)?] )?\[Server thread/INFO](?: \[(?:[\w.]+[./])?MinecraftServer/?])?: (.*)$""")

    fun dimensions(output: Path): List<String> {
        val snapshot = mapper.readTree(Files.readAllBytes(output.resolve("snapshot.json")))
        val result = mapper.readTree(Files.readAllBytes(output.resolve("dimensions.json")))
        val snapshotId = snapshot.path("snapshot_id")
        require(snapshotId.isTextual && snapshotId.textValue().isNotBlank() && snapshotId == result.path("snapshot_id")) {
            "dimension roster and completion must share a fresh snapshot ID"
        }
        require(result.path("schema").asText() == "bc.dimensions.v1" && result.path("complete").asBoolean(false) &&
            result.path("error_count").asInt(-1) == 0) { "live dimension probe is incomplete" }
        val values = result.path("loaded_dimensions")
        require(values.isArray && values.size() == result.path("loaded_dimension_count").asInt(-1)) {
            "live dimension roster count mismatch"
        }
        val registered = result.path("registered_dimensions")
        require(result.path("registered_dimension_registry").asText() == "minecraft:dimension" &&
            result.path("registered_dimension_registry_available").asBoolean(false) &&
            result.path("registered_dimension_count_matches_ids").asBoolean(false) &&
            result.path("registered_dimensions_loaded").asBoolean(false) &&
            registered.isArray && registered.size() == result.path("registered_dimension_count").asInt(-1) &&
            result.path("registered_not_loaded_dimensions").isArray &&
            result.path("registered_not_loaded_dimensions").size() == 0 &&
            result.path("loaded_not_registered_dimensions").isArray &&
            result.path("dynamic_loaded_dimensions").isArray &&
            result.path("loaded_not_registered_dimensions") == result.path("dynamic_loaded_dimensions")) {
            "actual LevelStem registered/loaded dimension roster is absent or incomplete"
        }
        fun idsFrom(roster: com.fasterxml.jackson.databind.JsonNode) = roster.map { node ->
            require(node.isTextual && dimensionId.matches(node.textValue())) { "invalid native dimension identifier" }
            node.textValue()
        }
        val ids = idsFrom(values)
        val registeredIds = idsFrom(registered)
        val dynamicIds = idsFrom(result.path("dynamic_loaded_dimensions"))
        val equalClaim = result.path("registered_loaded_dimensions_match")
        require(ids.isNotEmpty() && ids.size == ids.toSet().size && "minecraft:overworld" in ids &&
            equalClaim.isBoolean && equalClaim.booleanValue() == (registeredIds.toSet() == ids.toSet()) &&
            registeredIds.isNotEmpty() && registeredIds.size == registeredIds.toSet().size &&
            registeredIds.toSet().all { it in ids } && dynamicIds.size == dynamicIds.toSet().size &&
            dynamicIds.toSet() == (ids.toSet() - registeredIds.toSet())) {
            "actual LevelStem and live loaded dimension IDs differ, duplicate or omit dimensions"
        }
        return ids
    }

    /** The packaged server can differ from the checkout or the client manifest. */
    fun forgeTpsSource(serverLog: String): String {
        // Log4j shortens the logger and includes its marker in the pack-session profile.
        val banner = Regex("""(?m)^\[\S+] \[[^\]\r\n]+/INFO] \[[\w.]+\.MinecraftForge(?:/FORGE)?]: MinecraftForge v(\d+\.\d+\.\d+) Initialized$""")
        val version = banner.findAll(serverLog).map { it.groupValues[1] }.distinct().singleOrNull()
        requireNotNull(version) { "missing or conflicting Forge initialization versions in the server log" }
        return "Forge $version /forge tps Overall Mean TPS"
    }

    /** /forge tps overall mean of the actual server tick-time ring. */
    fun overallTps(consoleAfterCommand: String): Double = requireNotNull(overallTpsOrNull(consoleAfterCommand)) {
        "one fresh Forge overall TPS result required; observed none"
    }

    fun overallTpsOrNull(consoleAfterCommand: String): Double? {
        val samples = consoleAfterCommand.lineSequence().mapNotNull { record ->
            val message = serverReply.matchEntire(record)?.groupValues?.get(1) ?: return@mapNotNull null
            if (!message.startsWith("Overall:")) return@mapNotNull null
            val sample = requireNotNull(tpsLine.matchEntire(message)) { "malformed Forge overall TPS record" }
            val ms = sample.groupValues[1].toDouble()
            val tps = sample.groupValues[2].toDouble()
            require(ms.isFinite() && tps.isFinite() && tps in 0.0..20.0001) { "invalid Forge overall TPS values" }
            tps
        }.toList()
        require(samples.size <= 1) { "one fresh Forge overall TPS result required; observed ${samples.size}" }
        return samples.singleOrNull()
    }
}
