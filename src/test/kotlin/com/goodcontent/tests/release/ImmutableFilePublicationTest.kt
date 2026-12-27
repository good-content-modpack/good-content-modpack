package com.goodcontent.tests.release

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path
import java.util.concurrent.CyclicBarrier
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

class ImmutableFilePublicationTest {
    @TempDir lateinit var root: Path

    @Test fun racingWritersCannotReplaceOrPartiallyPublishTheWinningMarker() {
        val target = root.resolve("claim.json")
        val pool = Executors.newFixedThreadPool(2)
        val start = CyclicBarrier(2)
        val payloads = listOf(ByteArray(100_003) { 0x61 }, ByteArray(100_004) { 0x62 })
        try {
            val results = payloads.mapIndexed { index, data -> pool.submit<Pair<Int, Boolean>> {
                start.await(5, TimeUnit.SECONDS)
                index to runCatching { publishImmutableFile(target, data) }.fold({ true }, { failure ->
                    assertInstanceOf(IllegalArgumentException::class.java, failure)
                    false
                })
            } }.map { it.get(5, TimeUnit.SECONDS) }
            val winner = results.single { it.second }.first
            assertArrayEquals(payloads[winner], Files.readAllBytes(target))
            assertThrows(IllegalArgumentException::class.java) { publishImmutableFile(target, byteArrayOf(0)) }
            assertArrayEquals(payloads[winner], Files.readAllBytes(target))
            assertEquals(listOf(target), Files.list(root).use { it.toList() })
        } finally {
            pool.shutdownNow()
        }
    }

    @Test fun danglingSymlinkDoesNotCountAsAVacantClaim() {
        val target = Files.createSymbolicLink(root.resolve("claim.json"), Path.of("missing"))
        assertThrows(IllegalArgumentException::class.java) { publishImmutableFile(target, byteArrayOf(1)) }
        assertEquals(Path.of("missing"), Files.readSymbolicLink(target))
        assertFalse(Files.exists(root.resolve("missing")))
    }
}
