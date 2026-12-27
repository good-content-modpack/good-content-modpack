package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Path
import kotlin.io.path.writeText

class LogDiagnosticsTest {
    @TempDir lateinit var directory: Path

    @Test fun `records warning and error lines without failing on nonfatal messages`() {
        val server = directory.resolve("server.log")
        server.writeText("[01:02:03] [Server thread/WARN] [forge/]: kept warning\n" +
            "[01:02:04] [Server thread/ERROR] [mod/]: kept error\n" +
            "[01:02:05] [Server thread/INFO] [mod/]: normal\n")
        val report = recordLogDiagnostics(directory, mapOf("server" to server, "client" to directory.resolve("missing.log")))
        val rows = directory.resolve("log-diagnostics.jsonl").toFile().readLines().map {
            jacksonObjectMapper().readTree(it)
        }
        assertEquals(listOf("WARN", "ERROR"), rows.map { it.path("level").asText() })
        assertEquals(listOf(1L, 2L), rows.map { it.path("line").asLong() })
        @Suppress("UNCHECKED_CAST")
        val counts = report["counts"] as Map<String, Map<String, Int>>
        assertEquals(1, counts.getValue("server").getValue("WARN"))
        assertEquals(1, counts.getValue("server").getValue("ERROR"))
        assertEquals(0, counts.getValue("client").getValue("WARN"))
        @Suppress("UNCHECKED_CAST")
        val present = report["raw_logs_retained"] as Map<String, Boolean>
        assertFalse(present.getValue("client"))
    }

    @Test fun `Heat log inventory attributes qualification and restore peer warnings separately`() {
        val peer = directory.resolve("peer.log")
        qualificationLog(peer).writeText("[01:02:03] [Render thread/WARN] [fixture/]: qualification peer only\n")
        peer.writeText("[01:02:04] [Render thread/ERROR] [fixture/]: restored peer only\n")
        val logs = runtimeDiagnosticLogs(directory, peer)
        assertEquals(setOf("server", "client", "display", "peer", "qualify-server", "qualify-client", "qualify-display", "qualify-peer"), logs.keys)
        assertEquals(setOf("server", "client", "display"), runtimeDiagnosticLogs(directory, null).keys)
        val report = recordLogDiagnostics(directory, logs)
        val mapper = jacksonObjectMapper()
        val rows = directory.resolve("log-diagnostics.jsonl").toFile().readLines().map(mapper::readTree)
        assertEquals(listOf("peer" to "ERROR", "qualify-peer" to "WARN"), rows.map { it.path("log").asText() to it.path("level").asText() })
        val signatures = mapper.readTree(Path.of(report.getValue("signatures") as String).toFile())
        val warning = signatures.path("signatures").single { it.path("headline").asText().contains("qualification peer only") }
        assertEquals("qualify-peer", warning.path("occurrences").single().path("source").asText())
        assertEquals(qualificationLog(peer).toString(), signatures.path("raw_logs").path("qualify-peer").asText())
    }
}
