package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.nio.file.Files
import java.nio.file.Path

internal data class RuntimeLogHeader(val level: String, val time: IntRange? = null) {
    val diagnostic get() = level == "WARN" || level == "ERROR" || level == "FATAL"
}

private val level = "TRACE|DEBUG|INFO|WARN|ERROR|FATAL"
private val clock = "\\[\\d{2}:\\d{2}:\\d{2}(?:[.,]\\d+)?]"
private val runtimeLogHeaders = listOf(
    Regex("""^($clock)[ \t]+\[[^]\r\n]+/($level)](?:[ \t]|$)"""), // Forge console
    Regex("""^($clock)[ \t]+\[[^]\r\n]+][ \t]+\[($level)](?:[ \t]|$)"""), // client launcher
    Regex("""^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}(?:[.,]\d{3})?)[ \t]+($level)(?:[ \t]|$)"""), // ISO
    Regex("""^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2},\d{3})[ \t]+\S+[ \t]+($level)(?:[ \t]|$)"""), // Log4j status
    Regex("""^prestige supervisor: (\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z)[ \t]+\[($level)](?:[ \t]|$)"""),
)
private val launcherProgress = Regex("""^\[[ \t]*(?:\.\.|OK)[ \t]*](?:[ \t]|$)""")

internal fun runtimeLogHeader(source: String, line: String): RuntimeLogHeader? {
    for (pattern in runtimeLogHeaders) pattern.find(line)?.let { header ->
        return RuntimeLogHeader(header.groupValues[2], header.groups[1]?.range)
    }
    if (source.removePrefix("qualify-") == "client" && launcherProgress.containsMatchIn(line)) return RuntimeLogHeader("INFO")
    if (source.removePrefix("qualify-") == "display") {
        if (line.startsWith("Warning: ")) return RuntimeLogHeader("WARN")
        if (line == "Fatal server error:") return RuntimeLogHeader("FATAL")
    }
    return null
}

internal fun qualificationLog(log: Path): Path = log.resolveSibling("qualify-${log.fileName}")

internal fun runtimeDiagnosticLogs(directory: Path, peerLog: Path?): Map<String, Path> {
    val active = linkedMapOf("server" to directory.resolve("server.log"), "client" to directory.resolve("client.log"),
        "display" to directory.resolve("display.log"))
    if (peerLog == null) return active
    active["peer"] = peerLog
    return active + active.entries.associate { (role, log) -> "qualify-$role" to qualificationLog(log) }
}

/** Keep an indexed view of nonfatal messages as well as the complete raw logs. */
internal fun recordLogDiagnostics(directory: Path, logs: Map<String, Path>): Map<String, Any> {
    val mapper = jacksonObjectMapper()
    val output = directory.resolve("log-diagnostics.jsonl")
    val counts = linkedMapOf<String, MutableMap<String, Int>>()
    Files.newBufferedWriter(output).use { writer ->
        logs.forEach { (name, log) ->
            val levels = linkedMapOf("WARN" to 0, "ERROR" to 0, "FATAL" to 0)
            counts[name] = levels
            if (Files.isRegularFile(log)) Files.newBufferedReader(log).use { reader ->
                var number = 0L
                while (true) {
                    val line = reader.readLine() ?: break
                    number++
                    val level = runtimeLogHeader(name, line)?.takeIf { it.diagnostic }?.level ?: continue
                    levels[level] = levels.getValue(level) + 1
                    writer.write(mapper.writeValueAsString(mapOf(
                        "log" to name, "line" to number, "level" to level, "text" to line)))
                    writer.newLine()
                }
            }
        }
    }
    val signatures = recordLogSignatures(directory, logs)
    return mapOf("path" to output.toString(), "counts" to counts,
        "signatures" to signatures.toString(),
        "raw_logs_retained" to logs.mapValues { (_, path) -> Files.isRegularFile(path) })
}
