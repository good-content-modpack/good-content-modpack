package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test

class LogSignaturesTest {
    @org.junit.jupiter.api.io.TempDir lateinit var directory: java.nio.file.Path

    @Test fun `repeated warning flood retains exact counts but bounded occurrence samples`() {
        val log = directory.resolve("server.log")
        java.nio.file.Files.newBufferedWriter(log).use { writer ->
            repeat(10000) { writer.write("[12:00:00] [Server thread/WARN] Repeated optional warning\n") }
        }
        val result = recordLogSignatures(directory, mapOf("server" to log))
        val doc = com.fasterxml.jackson.module.kotlin.jacksonObjectMapper().readTree(result.toFile())
        val group = doc.path("signatures").single()
        assertEquals(10000, group.path("count").asInt())
        assertTrue(group.path("occurrences").size() <= 40)
        assertEquals("unreviewed", doc.path("status").asText())
    }

    @Test fun `unique warning overflow is explicit and raw logs are retained`() {
        val log = directory.resolve("unique.log")
        java.nio.file.Files.newBufferedWriter(log).use { writer ->
            repeat(1025) { writer.write("[12:00:00] [Server thread/WARN] Distinct recipe test:item_$it\n") }
        }
        val output = recordLogSignatures(directory, mapOf("server" to log))
        val doc = com.fasterxml.jackson.module.kotlin.jacksonObjectMapper().readTree(output.toFile())
        assertFalse(doc.path("complete").asBoolean())
        assertEquals(1, doc.path("unindexed_events").asInt())
        assertTrue(doc.path("missing_expected_roles").isArray && doc.path("missing_expected_roles").isEmpty)
        assertEquals(1024, doc.path("signatures").size())
        assertTrue(java.nio.file.Files.exists(log))
    }

    @Test fun `multiline exceptions retain raw spans and are grouped rather than multiplied`() {
        val lines = listOf(
            "[12:00:00] [Server thread/ERROR] [example/]: Failed recipe minecraft:stick",
            "java.lang.IllegalStateException: unavailable",
            "\tat example.Owner.tick(Owner.java:25)",
            "[12:00:01] [Server thread/INFO] [example/]: still running",
            "[12:00:02] [Server thread/ERROR] [example/]: Failed recipe minecraft:stick",
            "java.lang.IllegalStateException: unavailable",
            "\tat example.Owner.tick(Owner.java:25)")
        val events = collectDiagnosticEvents("server", lines.asSequence())
        assertEquals(2, events.size); assertEquals(1L, events.first().firstLine); assertEquals(3L, events.first().lastLine)
        val groups = diagnosticSignatures(events)
        assertEquals(1, groups.size); assertEquals(2L, groups.single().count)
        assertEquals("java.lang.IllegalStateException", groups.single().exception)
        assertEquals("unreviewed", groups.single().reviewState)
    }
    @Test fun `signature normalization does not hide different recipe failures or error quantities`() {
        val events = collectDiagnosticEvents("server", sequenceOf(
            "[12:00:00] [Server thread/WARN] Failed recipe minecraft:stick code=123",
            "[12:00:01] [Server thread/WARN] Failed recipe minecraft:stone code=123",
            "[12:00:02] [Server thread/WARN] Failed recipe minecraft:stick code=124"))
        assertEquals(3, diagnosticSignatures(events).size)
    }
    @Test fun `only supported log headers start records and INFO terminates spans`() {
        val lines = listOf("payload WARN not a header", "[12:00:00] [main/INFO] payload FATAL not a diagnostic",
            "[12:00:01] [main] [FATAL] Failed Forge client", "java.lang.Error: request WARN inside exception",
            "  details ERROR payload", "[12:00:02] [main/DEBUG] ERROR ordinary debug message", "payload WARN ignored",
            "2026-12-28 01:01:40,687 main WARN Log4j bootstrap", "prestige supervisor: 2026-12-28T01:01:41Z [INFO] continued")
        val events = collectDiagnosticEvents("client", lines.asSequence())
        assertEquals(listOf("FATAL", "WARN"), events.map { it.severity })
        assertEquals(listOf(3L to 5L, 8L to 8L), events.map { it.firstLine to it.lastLine })
        assertEquals("java.lang.Error", events.first().exception)
        val log = java.nio.file.Files.write(directory.resolve("client.log"), lines)
        recordLogDiagnostics(directory, mapOf("client" to log))
        val mapper = com.fasterxml.jackson.module.kotlin.jacksonObjectMapper()
        assertEquals(events.map { it.firstLine }, java.nio.file.Files.readAllLines(directory.resolve("log-diagnostics.jsonl"))
            .map { mapper.readTree(it).path("line").asLong() })
    }

    @Test fun `long common visible headline does not collapse distinct suffixes`() {
        val prefix = "[12:00:00] [main/ERROR] " + "x".repeat(5000)
        val events = collectDiagnosticEvents("server", sequenceOf(prefix + " fixture:one", prefix + " fixture:two"))
        assertEquals(events[0].headline, events[1].headline)
        assertEquals(4096, events[0].headline.length)
        assertEquals(2, diagnosticSignatures(events).size)
    }

    @Test fun `large identifier is scanned once without hiding a qualified exception`() {
        val prefix = "[12:00:00] [main/ERROR] "
        val line = prefix + "x".repeat(180_000) + " test.pkg.NativeException: missing"
        assertTimeoutPreemptively(java.time.Duration.ofSeconds(3)) {
            val event = collectDiagnosticEvents("server", sequenceOf(line)).single()
            assertEquals("test.pkg.NativeException", event.exception)
        }
    }

    @Test fun `ISO timestamps do not consume separate signature slots`() {
        val log = directory.resolve("iso.log")
        java.nio.file.Files.newBufferedWriter(log).use { writer ->
            repeat(1100) { i ->
                val time = java.time.LocalTime.of(10, 0).plusSeconds(i.toLong()).toString().let { if (it.length == 5) "$it:00" else it }
                writer.write("2026-12-28 $time WARN identical recipe test:original\n")
            }
            writer.write("2026-12-29 11:00:00 WARN identical recipe test:different\n")
        }
        val signatures = computeLogSignatures(mapOf("server" to log))
        assertTrue(signatures.complete)
        assertEquals(listOf(1L,1100L), signatures.signatures.map { it.count }.sorted())
    }

    @Test fun `missing expected roles differ from intentional server only and overflow`() {
        val log = java.nio.file.Files.writeString(directory.resolve("server.log"), "[12:00:00] [main/WARN] optional\n")
        val absent = directory.resolve("client.log")
        val mapper = com.fasterxml.jackson.module.kotlin.jacksonObjectMapper()
        val missing = mapper.readTree(recordLogSignatures(directory, mapOf("server" to log, "client" to absent)).toFile())
        assertFalse(missing.path("complete").asBoolean())
        assertEquals(0L, missing.path("unindexed_events").asLong())
        assertEquals(listOf("client"), missing.path("missing_expected_roles").map { it.asText() })
        val serverOnly = computeLogSignatures(mapOf("server" to log))
        assertTrue(serverOnly.complete)
        assertTrue(serverOnly.missingExpectedRoles.isEmpty())
    }

    @Test fun `warnings remain diagnostic records not an automatic test failure`() {
        val groups = diagnosticSignatures(collectDiagnosticEvents("client", sequenceOf("[12:00:00] [Render thread/WARN] Optional shader disabled")))
        assertEquals("WARN", groups.single().severity)
        assertEquals("unreviewed", groups.single().reviewState)
    }
}
