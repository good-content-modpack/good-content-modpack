package com.goodcontent.tests.release

import com.fasterxml.jackson.databind.JsonNode
import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path

class VisualWorldLedgerTest {
    @TempDir lateinit var root: Path
    private val mapper = jacksonObjectMapper()
    private val candidates = mapper.readTree("""{"client_sha256":"unit client identity","server_sha256":"unit server identity"}""")
    private val firstId = "11111111-1111-1111-1111-111111111111"
    private val secondId = "22222222-2222-2222-2222-222222222222"

    private fun world(name: String, id: String): Path = Files.createDirectory(root.resolve(name)).also {
        Files.writeString(it.resolve(".bc-visual-world-id"), "$id\n")
    }

    private fun claim(session: Path, name: String, world: Path, id: String): VisualWorldClaim {
        val document = mapper.valueToTree<JsonNode>(mapOf("schema" to "bc.in_world_visual_session.v1",
            "run_id" to name, "world_directory" to world.toString(), "world_ownership_id" to id, "candidates" to candidates))
        return verifyVisualWorldClaim(session, document, candidates)
    }

    @Test fun invalidWorldCannotPoisonReplayChecksForAnIndependentReview() {
        val session = Files.writeString(root.resolve("capture.json"), "unit fixture session")
        val attempts = Files.createDirectory(root.resolve("attempts"))
        val review = root.resolve("review.json")
        val failedClaim = runCatching { claim(session, "invalid", root.resolve("missing"), firstId) }.getOrNull()
        assertNull(failedClaim)
        val diagnostic = recordVisualAttempt(attempts, review, "failed", failedClaim)
        assertEquals(root.resolve("attempts-submissions"), diagnostic.parent)
        assertFalse(mapper.readTree(diagnostic.toFile()).has("world_directory"))
        assertEquals(0L, Files.list(attempts).use { it.count() })
        val fresh = claim(session, "fresh", world("independent", secondId), secondId)
        assertDoesNotThrow { requireUnusedVisualWorld(attempts, fresh.sessionId, fresh.world, fresh.ownershipId) }
    }

    @Test fun verifiedFailedWorldStillBlocksReuseAndCopiedMarker() {
        val session = Files.writeString(root.resolve("capture.json"), "unit fixture session")
        val attempts = Files.createDirectory(root.resolve("attempts"))
        val failed = claim(session, "failed", world("first-world", firstId), firstId)
        assertEquals(attempts, recordVisualAttempt(attempts, root.resolve("old.json"), "failed", failed).parent)
        val alias = Files.createSymbolicLink(root.resolve("old-alias"), failed.world)
        val copied = world("copied", firstId)
        val independent = world("second-world", secondId)
        assertThrows(IllegalArgumentException::class.java) { requireUnusedVisualWorld(attempts, "new-session", alias, firstId) }
        assertThrows(IllegalArgumentException::class.java) { requireUnusedVisualWorld(attempts, "new-session", copied, firstId) }
        assertThrows(IllegalArgumentException::class.java) { requireUnusedVisualWorld(attempts, "failed", independent, secondId) }
        assertDoesNotThrow { requireUnusedVisualWorld(attempts, "new-session", independent, secondId) }
    }
}
