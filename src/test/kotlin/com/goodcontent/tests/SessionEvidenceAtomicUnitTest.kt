package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.IOException
import java.nio.file.Files
import java.nio.file.Path
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

class SessionEvidenceAtomicUnitTest {
    @TempDir lateinit var root: Path
    private val mapper = jacksonObjectMapper()
    private fun evidence(context: Map<String, Any?> = emptyMap()) = SessionEvidence(root, "unit-run", "tele-soak",
        CandidatePair(root, root.resolve("client.zip"), root.resolve("server.zip"), "a".repeat(64), "b".repeat(64)),
        eventContext = context)
    private val roster = mapOf("dimensions" to listOf("minecraft:overworld"))

    @Test fun eventHeaderAndDetachedContextAreCheckedBeforeChangingReceipt() {
        val source = mutableMapOf("marker" to mutableListOf("original"))
        val writer = evidence(source)
        source.getValue("marker").add("untrusted")
        source["extra"] = mutableListOf("unexpected")
        for (reserved in listOf("type", "time", "marker")) {
            assertThrows(IllegalArgumentException::class.java) {
                writer.event("dimension_roster", roster + (reserved to "injected"))
            }
        }
        writer.event("dimension_roster", roster)
        writer.finish(IllegalStateException("deliberate failure"))
        val raw = Files.readAllLines(writer.directory.resolve("events.jsonl")).map(mapper::readTree)
        assertEquals(listOf("session_started", "dimension_roster", "session_finished"), raw.map { it.path("type").asText() })
        assertTrue(raw.all { it.path("marker").map { node -> node.asText() } == listOf("original") && !it.has("extra") })
        val receipt = mapper.readTree(writer.directory.resolve("run.json").toFile())
        assertEquals(listOf("minecraft:overworld"), receipt.path("registered_dimensions").map { it.asText() })
    }

    @Test fun failedOrPartialEventAppendPoisonsFinalizationRatherThanPublishingAFalseReceipt() {
        val writer = evidence()
        val raw = writer.directory.resolve("events.jsonl")
        Files.move(raw, writer.directory.resolve("old-events.jsonl"))
        Files.createDirectory(raw)
        assertThrows(IOException::class.java) { writer.event("dimension_roster", roster) }
        assertThrows(IllegalStateException::class.java) { writer.finish(null) }
        assertThrows(IllegalStateException::class.java) { writer.event("late") }
        assertEquals("running", mapper.readTree(writer.directory.resolve("run.json").toFile()).path("status").asText())
    }

    @Test fun terminalFailureSealsTheSameBytesAgainstLaterEventAndSuccessWriters() {
        val writer = evidence()
        val exec = Executors.newFixedThreadPool(2)
        val start = CountDownLatch(1)
        try {
            val finish = exec.submit { start.await(); writer.finish(IllegalStateException("first failure")) }
            val write = exec.submit { start.await(); runCatching { writer.event("raced") }.exceptionOrNull()?.let {
                assertInstanceOf(IllegalStateException::class.java, it)
            } }
            start.countDown()
            finish.get(5, TimeUnit.SECONDS)
            write.get(5, TimeUnit.SECONDS)
        } finally { exec.shutdownNow() }
        val raw = writer.directory.resolve("events.jsonl")
        val path = writer.directory.resolve("run.json")
        val previous = Files.readAllBytes(path)
        val receipt = mapper.readTree(previous)
        assertThrows(IllegalStateException::class.java) { writer.finish(null) }
        assertThrows(IllegalStateException::class.java) { writer.event("late") }
        assertThrows(java.nio.file.FileAlreadyExistsException::class.java) { evidence() }
        val types = Files.readAllLines(raw).map { mapper.readTree(it).path("type").asText() }
        assertEquals("session_finished", types.last())
        assertEquals(1, types.count { it == "session_finished" })
        assertEquals("failed", receipt.path("status").asText())
        assertEquals(Hashes.sha256(raw), receipt.path("events_sha256").asText())
        assertArrayEquals(previous, Files.readAllBytes(path))
    }

    @Test fun primarySessionErrorSurvivesDiagnosticsAndFinalizationFailures() {
        val errors = SessionFailures()
        val first = IllegalStateException("fixture run failed")
        val diagnostic = IOException("diagnostic write failed")
        val terminal = IOException("could not publish terminal evidence")
        var collected = false
        errors.record(first)
        errors.attempt { throw diagnostic }
        errors.attempt { collected = true }
        errors.attempt { throw terminal }
        errors.record(first)
        assertSame(first, errors.primary)
        assertTrue(collected)
        assertArrayEquals(arrayOf(diagnostic, terminal), first.suppressed)
        val onlyFinal = SessionFailures()
        onlyFinal.attempt { throw terminal }
        assertSame(terminal, onlyFinal.primary)
    }
}