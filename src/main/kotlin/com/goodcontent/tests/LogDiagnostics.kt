package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.nio.file.Files
import java.nio.file.Path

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
    val pattern = Regex("""(?:\[[^]\r\n]*/|\s)(WARN|ERROR|FATAL)\b""")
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
                    val level = pattern.find(line)?.groupValues?.get(1) ?: continue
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
