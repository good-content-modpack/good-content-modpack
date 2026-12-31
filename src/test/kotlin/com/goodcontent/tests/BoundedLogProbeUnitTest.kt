package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.StandardOpenOption.APPEND

class BoundedLogProbeUnitTest {
    @TempDir lateinit var root: Path
    private val good = "[12:00:00] [Server thread/INFO]: Overall: Mean tick time: 12.3 ms. Mean TPS: 20.0\n"

    @Test fun boundedSnapshotContinuesWithoutRescanningAndPreservesSplitUtf8AndLines() {
        val log = root.resolve("client.log")
        val original = "a\n🐀\r\nlong then newline\n"
        Files.writeString(log, original)
        val cursor = LogCursor(log, maxPollBytes = 4)
        val batch = cursor.poll()
        assertEquals(listOf("a"), batch.lines)
        assertEquals(4L, cursor.nextOffset)
        assertEquals(original.toByteArray().size.toLong(), batch.observedEnd)
        Files.writeString(log, "after snapshot\n", APPEND)
        val fromSnapshot = mutableListOf<String>()
        while (cursor.nextOffset < batch.observedEnd) fromSnapshot += cursor.poll(batch.observedEnd).lines
        assertEquals(listOf("🐀", "long then newline"), fromSnapshot)
        val remaining = mutableListOf<String>()
        while (cursor.nextOffset < Files.size(log)) remaining += cursor.poll().lines
        assertEquals(listOf("after snapshot"), remaining)
    }

    @Test fun appendedThreeAndFourByteCodepointsStayIntactAcrossPolls() {
        val log = Files.createFile(root.resolve("partial.log"))
        val cursor = LogCursor(log)
        for (symbol in listOf("漢", "🐀")) {
            val bytes = symbol.toByteArray()
            val offset = cursor.nextOffset
            Files.write(log, bytes.copyOfRange(0, 2), APPEND)
            assertTrue(cursor.poll().lines.isEmpty())
            assertEquals(offset + 2, cursor.nextOffset)
            Files.write(log, bytes.copyOfRange(2, bytes.size), APPEND)
            assertTrue(cursor.poll().lines.isEmpty())
            Files.writeString(log, "\n", APPEND)
            assertEquals(listOf(symbol), cursor.poll().lines)
            assertTrue(cursor.poll().lines.isEmpty())
        }
    }

    @Test fun readinessWaitsForFinalSupervisedLaunchAndNeverReplaysEarlierLogs() {
        val witness = ServerStartupLog(supervised = true)
        val ready = "[12:00:00] [Server thread/INFO]: Done (1.4s)! For help"
        val log = Files.writeString(root.resolve("startup.log"), "$ready\n")
        val cursor = LogCursor(log)
        cursor.poll().lines.forEach(witness::accept)
        assertFalse(witness.ready)
        Files.writeString(log, "launching current world under lifecycle supervision\n" + ready.dropLast(1), APPEND)
        cursor.poll().lines.forEach(witness::accept)
        assertFalse(witness.ready)
        Files.writeString(log, "p\n", APPEND)
        cursor.poll().lines.forEach(witness::accept)
        assertTrue(witness.ready)
        assertTrue(cursor.poll().lines.isEmpty())
        witness.accept("launching current world under lifecycle supervision")
        assertFalse(witness.ready)
        assertThrows(IllegalStateException::class.java) { witness.accept("Failed to start the minecraft server") }
    }

    @Test fun forgeLoginWaitsForAFreshServerThreadReplyAfterDone() {
        val marker = "BC_READY_this-boot"
        val line = "[00:44:40] [Server thread/INFO] [minecraft/MinecraftServer]: [Not Secure] [Server] $marker"
        val log = Files.writeString(root.resolve("join.log"), "$line\n[00:44:38] [Server thread/INFO]: Done (1.4s)! For help\n")
        val response = LogCursor(log, Files.size(log))
        fun ready() = response.anyLine { serverTickReply(it, marker) }
        assertFalse(ready())
        for (wrong in listOf("say $marker", line.replace("Server thread", "main"), line.replace(marker, "BC_READY_old"), "$line extra")) {
            Files.writeString(log, "$wrong\n", APPEND)
            assertFalse(ready())
        }
        Files.writeString(log, line, APPEND)
        assertFalse(ready())
        Files.writeString(log, "\n", APPEND)
        assertTrue(ready())
        assertTrue(serverTickReply(line.replace("[Not Secure] ", ""), marker))
    }

    @Test fun onePollIsBoundedAcrossLargeBacklogAndUnterminatedLineFailsClosed() {
        val log = Files.writeString(root.resolve("large.log"), "line\n".repeat(200_000))
        val cursor = LogCursor(log, maxPollBytes = 100)
        assertEquals(20, cursor.poll().lines.size)
        assertEquals(100L, cursor.nextOffset)
        assertEquals(20, cursor.poll().lines.size)
        assertEquals(200L, cursor.nextOffset)
        Files.writeString(log, "no newline")
        val partial = LogCursor(log, maxPollBytes = 4, maxLineBytes = 5)
        assertTrue(partial.poll().lines.isEmpty())
        assertThrows(IllegalStateException::class.java) { partial.poll() }
    }

    @Test fun TPSScannerWaitsOnlyForIncompleteRecordAndFailsOnDuplicateMalformedOrTruncatedEvidence() {
        val log = Files.writeString(root.resolve("server.log"), good.dropLast(1))
        val split = ForgeTpsReply(LogCursor(log))
        assertNull(split.poll())
        Files.writeString(log, "\n", APPEND)
        assertEquals(20.0, split.poll())

        Files.writeString(log, good + good)
        val doubled = ForgeTpsReply(LogCursor(log, maxPollBytes = good.length + 3))
        assertNull(doubled.poll(), "wait for the rest of the captured window before accepting a sample")
        assertThrows(IllegalArgumentException::class.java) { doubled.poll() }
        Files.writeString(log, good.replace("20.0", "wrong"))
        assertThrows(IllegalArgumentException::class.java) { ForgeTpsReply(LogCursor(log)).poll() }
        Files.writeString(log, good.dropLast(1))
        val truncated = ForgeTpsReply(LogCursor(log))
        assertNull(truncated.poll())
        Files.writeString(log, "short")
        assertThrows(IllegalStateException::class.java) { truncated.poll() }
    }

    @Test fun slowClientProofDoesNotBlockFirstTPSObservation() {
        var now = 0L
        var requests = 0
        var readCalls = 0
        val clock = { now }
        val probe = TpsWhileProvingClient(clock, ProbeDeadline(clock, 30), 8,
            { readCalls++; if (now >= 11) 19.5 else null }) {
            requests++
            val poll: () -> Boolean = { now >= 21 }
            poll
        }
        assertNull(probe.poll())
        now = 8; assertNull(probe.poll()); assertEquals(1, requests)
        now = 11; assertNull(probe.poll()); assertEquals(3, readCalls)
        now = 21; assertEquals(19.5, probe.poll()); assertEquals(3, readCalls)
        assertEquals(1, requests)
    }

    @Test fun missingTPSOrExpiredClientProofCannotBorrowTheOtherProbeDeadline() {
        var now = 0L
        val clock = { now }
        val none = TpsWhileProvingClient(clock, ProbeDeadline(clock, 30), 8, { null }) { { true } }
        now = 8; assertNull(none.poll())
        now = 30; assertThrows(IllegalStateException::class.java) { none.poll() }
        now = 8
        val separate = TpsWhileProvingClient(clock, ProbeDeadline(clock, 30), 8, { if (now >= 9) 19.5 else null }) {
            val freshness = ProbeDeadline(clock, 12)
            val poll: () -> Boolean = { freshness.requireOpen("client fixture proof"); false }
            poll
        }
        assertNull(separate.poll())
        now = 9; assertNull(separate.poll())
        now = 12; assertThrows(IllegalStateException::class.java) { separate.poll() }
    }
}
