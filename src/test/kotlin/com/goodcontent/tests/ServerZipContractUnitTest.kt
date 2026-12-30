package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.IOException
import java.nio.file.Files
import java.nio.file.Path
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class ServerZipContractUnitTest {
    @TempDir lateinit var root: Path
    private fun zip(vararg rows: Pair<String, String>): Path = Files.createTempFile(root, "server-fixture", ".zip").also { file ->
        ZipOutputStream(Files.newOutputStream(file)).use { out ->
            for ((name, value) in rows) {
                out.putNextEntry(ZipEntry(name))
                out.write(value.toByteArray())
                out.closeEntry()
            }
        }
    }

    @Test fun requiresOnePopulatedCanonicalDirectoryRootBeforeAnyWrite() {
        val destination = root.resolve("fixture")
        for (archive in listOf(
            zip("server/../outside.txt" to "never extract"), zip("server" to "regular root"), zip("server/" to ""),
            zip("server/ok.txt" to "ok", "other/extra.txt" to "unexpected"), zip("server/./data" to "not canonical"),
            zip("server/sub" to "file", "server/sub/conflict" to "cannot be its descendant"),
            zip("server/" to "", "server/data/" to "", "server//data/entry" to "not canonical"),
        )) {
            assertThrows(IllegalArgumentException::class.java) { ZipContracts.extract(archive, destination) }
            assertFalse(Files.exists(destination))
        }
        val archive = zip("server/first/second.txt" to "leaf", "server/" to "", "server/first/" to "")
        assertEquals(destination.resolve("server"), ZipContracts.extract(archive, destination))
        assertEquals("leaf", Files.readString(destination.resolve("server/first/second.txt")))
    }

    @Test fun sessionPreparationRequiresBothIndependentInputsBeforeProceeding() {
        val client = zip("manifest.json" to "{}", "good-content-artifacts.json" to
            """{"schema":"bc.client_artifacts.v1","artifacts":[]}""", "overrides/options.txt" to "client")
        val server = zip("server/server.properties" to "level-name=world\n") // deliberately no launcher
        val pair = CandidatePair(root, client, server, Hashes.sha256(client), Hashes.sha256(server))
        val scripts = Files.createDirectories(root.resolve("src/main/resources"))
        Files.copy(Path.of("src/main/resources/materialize_client.py"), scripts.resolve("materialize_client.py"))
        val request = SessionRequest(SessionTier.SMOKE)
        val evidence = SessionEvidence(root, "prepared", "smoke", pair)
        val failure = assertThrows(IllegalArgumentException::class.java) { PackSession(evidence, request).prepare() }
        assertTrue(failure.message.orEmpty().contains("lacks its launcher"))
        assertEquals("client", Files.readString(evidence.fixture.resolve("client/options.txt")))
        assertTrue(Files.exists(evidence.fixture.resolve("server/server/server.properties")))
        pair.assertUnchanged()

        val invalid = zip("unexpected" to "not a client")
        val broken = SessionEvidence(root, "invalid", "smoke", pair.copy(client = invalid, clientSha256 = Hashes.sha256(invalid)))
        val error = assertThrows(IllegalStateException::class.java) { PackSession(broken, request).prepare() }
        assertTrue(error.message.orEmpty().contains("client materialization failed"))
        assertFalse(Files.readString(broken.directory.resolve("events.jsonl")).contains("fixture_files_ready"))
    }

    @Test fun linkedAncestorsAndExistingExtractionDirectoriesAreNeverReused() {
        val outside = Files.createDirectory(root.resolve("outside"))
        val link = Files.createSymbolicLink(root.resolve("linked"), outside)
        val archive = zip("server/a" to "never write")
        assertThrows(IllegalArgumentException::class.java) { ZipContracts.extract(archive, link.resolve("fixture")) }
        assertThrows(IOException::class.java) { ZipContracts.extract(archive, link) }
        val existing = Files.createDirectories(root.resolve("existing/server"))
        Files.createSymbolicLink(existing.resolve("a"), outside.resolve("a"))
        assertThrows(IOException::class.java) { ZipContracts.extract(archive, existing.parent) }
        assertTrue(Files.isSymbolicLink(existing.resolve("a")))
        Files.list(outside).use { assertEquals(0L, it.count()) }
    }

    @Test fun countMemberAndTotalLimitsAreEnforcedBeforeMaterialization() {
        val destination = root.resolve("fixture")
        val archive = zip("server/a" to "aaaa", "server/b" to "bbbb")
        for (limits in listOf(ZipContracts.Limits(entries = 1), ZipContracts.Limits(memberBytes = 3), ZipContracts.Limits(totalBytes = 7))) {
            assertThrows(IllegalArgumentException::class.java) { ZipContracts.extract(archive, destination, limits) }
            assertFalse(Files.exists(destination))
        }
        assertEquals(destination.resolve("server"), ZipContracts.extract(archive, destination,
            ZipContracts.Limits(entries = 2, memberBytes = 4, totalBytes = 8)))
    }

    @Test fun streamNeverWritesUnadmittedBytesAndFailureRemovesOnlyOwnedTree() {
        for ((declared, budget) in listOf(5L to 8L, 8L to 5L)) {
            val output = ByteArrayOutputStream()
            assertThrows(IllegalArgumentException::class.java) {
                ZipContracts.copyMember(ByteArrayInputStream(ByteArray(8)), output, declared, budget, "member", ByteArray(4))
            }
            assertEquals(4, output.size())
        }
        val destination = root.resolve("fixture")
        val other = Files.writeString(root.resolve("previous-evidence"), "retain")
        val archive = zip("server/accepted-file" to "written", "server/" + "x".repeat(300) to "filesystem refusal")
        assertThrows(IOException::class.java) { ZipContracts.extract(archive, destination) }
        assertFalse(Files.exists(destination))
        assertEquals("retain", Files.readString(other))
    }
}
