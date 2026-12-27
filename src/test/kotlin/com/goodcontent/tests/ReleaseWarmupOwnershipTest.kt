package com.goodcontent.tests

import com.goodcontent.tests.release.requireReleaseRunId
import com.goodcontent.tests.release.withReleaseDependencyWarmup
import java.io.IOException
import java.nio.file.FileAlreadyExistsException
import java.nio.file.Files
import java.nio.file.Path
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir

class ReleaseWarmupOwnershipTest {
    @TempDir lateinit var root: Path

    @Test fun `run identifiers cannot escape the warmup parent`() {
        for (run in listOf("../existing", "x/../../existing", "x\\..\\existing", "/tmp/existing", ".", "..", "", "a".repeat(129))) {
            assertThrows(IllegalArgumentException::class.java) { requireReleaseRunId(run) }
            assertThrows(IllegalArgumentException::class.java) { withReleaseDependencyWarmup(root, run) { fail<Unit>("resolver started") } }
        }
        assertDoesNotThrow { requireReleaseRunId("20261227T092000Z-42.1") }
        assertFalse(Files.exists(root.resolve("build")))
    }

    @Test fun `collision preserves the former owner and failed resolver cleans only its own directory`() {
        val existing = Files.createDirectories(root.resolve("build/release-dependency-warmup/existing"))
        val precious = Files.writeString(existing.resolve("owner-data"), "keep")
        assertThrows(FileAlreadyExistsException::class.java) {
            withReleaseDependencyWarmup(root, "existing") { fail<Unit>("resolver started in a directory it does not own") }
        }
        val failure = IOException("resolver failed")
        val caught = assertThrows(IOException::class.java) {
            withReleaseDependencyWarmup(root, "new-run") { dir ->
                Files.writeString(dir.resolve("temporary"), "partial")
                throw failure
            }
        }
        assertSame(failure, caught)
        assertFalse(Files.exists(existing.resolveSibling("new-run")))
        assertEquals("keep", Files.readString(precious))
    }

    @Test fun `a resolver cannot transfer cleanup ownership by replacing its directory`() {
        val replacement = root.resolve("build/release-dependency-warmup/run")
        val moved = replacement.resolveSibling("moved")
        assertThrows(IllegalArgumentException::class.java) {
            withReleaseDependencyWarmup(root, "run") { dir ->
                Files.move(dir, moved)
                Files.createDirectory(dir)
                Files.writeString(dir.resolve("other-owner"), "keep")
            }
        }
        assertEquals("keep", Files.readString(replacement.resolve("other-owner")))
        assertTrue(Files.isDirectory(moved))
    }
}
