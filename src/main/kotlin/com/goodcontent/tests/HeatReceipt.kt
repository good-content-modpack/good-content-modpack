package com.goodcontent.tests

import com.fasterxml.jackson.databind.JsonNode
import com.fasterxml.jackson.databind.ObjectMapper
import java.nio.file.Files
import java.nio.file.Path
import java.security.MessageDigest
import java.util.HexFormat

/** Validate exact numeric and lifecycle evidence before treating a native result as acceptance. */
internal object HeatReceipt {
    fun exactLong(node: JsonNode, field: String): Long {
        val number = node.path(field)
        require(number.isIntegralNumber && number.canConvertToLong()) { "missing or invalid integral $field" }
        return number.longValue()
    }

    fun verifyTicks(case: JsonNode, minimum: Int): List<Long> {
        val start = exactLong(case, "start")
        val end = exactLong(case, "end")
        require(start >= 0 && end >= start && end - start >= minimum) { "invalid heat case interval" }
        val samples = case.path("samples")
        require(samples.isArray && !samples.isEmpty) { "missing heat samples" }
        val elapsed = end - start
        val ticks = samples.map { exactLong(it, "tick") }
        require(ticks.all { it in 0..elapsed } && ticks.zipWithNext().all { (left, right) -> left <= right }
            && ticks.last() == elapsed) { "invalid heat sample chronology" }
        return ticks
    }

    fun verifyPersistence(id: String, samples: JsonNode, ticks: List<Long>) {
        require(id == "chunk_reload" || id == "restart")
        require(ticks.size == (if (id == "chunk_reload") 5 else 2) && samples.size() == ticks.size)
        val reconnect = ticks[ticks.size - 2]
        val after = ticks.last()
        require(reconnect >= 20 && after - reconnect >= 8) { "heat reconnect did not observe eight connected ticks" }
        if (id == "chunk_reload") {
            val before = ticks[1]
            val unloaded = ticks[2]
            require(before >= 20 && unloaded > before && reconnect - unloaded >= 60) { "heat chunk reload lacks ordered unload dwell" }
        }
        val previous = samples[ticks.size - 2]
        val next = samples.last()
        fun measure(row: JsonNode, field: String): Double {
            val value = row.path(field)
            require(value.isNumber && value.doubleValue().isFinite()) { "missing or invalid heat $field" }
            return value.doubleValue()
        }
        fun balanced(row: JsonNode) = kotlin.math.abs(
            measure(row, "source") + measure(row, "pipe") + measure(row, "sink") - 480.0
        ) < .02
        require(measure(previous, "source") == 280.0 && measure(previous, "pipe") == 100.0 && measure(previous, "sink") == 100.0 &&
            balanced(previous) && measure(next, "source") < 280 && measure(next, "sink") > 100 && balanced(next)) {
            "heat reconnect or post-transfer ledger mismatch"
        }
    }

    fun mods(report: JsonNode, phase: String, expected: Set<String>): JsonNode {
        require(report.path("phase").isTextual && report.path("phase").textValue() == phase && exactLong(report, "seed") == 424242L)
        val mods = report.path("mods")
        require(mods.isObject && mods.all { it.isTextual && it.textValue().isNotBlank() } && expected.all(mods::has)) {
            "heat report missing mods or contains invalid versions"
        }
        return mods
    }

    data class Captured(val data: JsonNode, val sha256: String)

    fun readRetained(path: Path, mapper: ObjectMapper): Captured {
        val bytes = Files.readAllBytes(path)
        return Captured(mapper.readTree(bytes), HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)))
    }
}
