package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.FileAlreadyExistsException
import java.nio.file.Files
import java.nio.file.Path

class SessionEvidenceDirectoryTest {
    @TempDir lateinit var temp: Path

    private fun pair(root: Path) = CandidatePair(root, root.resolve("client"), root.resolve("server"), "client", "server")

    @Test fun linkedRunOrEvidenceAncestorNeverCreatesOutsideTier() {
        val outside = Files.createDirectory(temp.resolve("outside"))
        for (part in listOf("generated", "generated/test-evidence", "generated/test-evidence/unit-run")) {
            val root = Files.createTempDirectory(temp, "project-")
            val link = root.resolve(part)
            Files.createDirectories(link.parent)
            Files.createSymbolicLink(link, outside)
            assertThrows(IllegalArgumentException::class.java) { SessionEvidence(root, "unit-run", "smoke", pair(root)) }
            assertTrue(Files.list(outside).use { it.findAny().isEmpty })
            assertEquals(outside, Files.readSymbolicLink(link))
        }
    }

    @Test fun overrideMustRemainFreshAndInsideExactRun() {
        val root = Files.createDirectory(temp.resolve("project"))
        val evidence = root.resolve("generated/test-evidence")
        assertThrows(IllegalArgumentException::class.java) {
            SessionEvidence(root, "unit-run", "smoke", pair(root), ownedDirectory = evidence.resolve("other-run/smoke"))
        }
        assertFalse(Files.exists(evidence))
        val run = Files.createDirectories(evidence.resolve("unit-run"))
        val owned = run.resolve("fixture-session")
        val session = SessionEvidence(root, "unit-run", "smoke", pair(root), ownedDirectory = owned)
        assertEquals(owned, session.directory)
        assertTrue(Files.isRegularFile(owned.resolve("events.jsonl")))
        assertThrows(FileAlreadyExistsException::class.java) {
            SessionEvidence(root, "unit-run", "smoke", pair(root), ownedDirectory = owned)
        }
        assertEquals(1, Files.readAllLines(owned.resolve("events.jsonl")).size)
        val linked = Files.createSymbolicLink(run.resolve("foreign"), temp.resolve("missing"))
        assertThrows(FileAlreadyExistsException::class.java) {
            SessionEvidence(root, "unit-run", "smoke", pair(root), ownedDirectory = linked)
        }
        assertFalse(Files.exists(temp.resolve("missing")))
    }
}
