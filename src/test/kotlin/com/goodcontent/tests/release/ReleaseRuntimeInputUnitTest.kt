package com.goodcontent.tests.release

import com.goodcontent.tests.CandidatePair
import com.goodcontent.tests.Hashes
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path
import java.util.jar.JarEntry
import java.util.jar.JarFile
import java.util.jar.JarOutputStream
import java.util.zip.CRC32
import java.util.zip.Deflater
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class ReleaseRuntimeInputUnitTest {
    @TempDir lateinit var root: Path
    private val ordinary = ActiveMod("fixture", "fixture", "fixture.jar", listOf("stageRuntimeJar"))
    private val particle = ActiveMod("first-person-particle-culling", "clearance", PARTICLE_CLIENT_JAR, emptyList())

    private fun writeZip(path: Path, files: Map<String, ByteArray>) {
        ZipOutputStream(Files.newOutputStream(path)).use { zip -> files.forEach { (name, bytes) ->
            zip.putNextEntry(ZipEntry(name)); zip.write(bytes); zip.closeEntry()
        } }
    }

    private fun fixtureJar(path: Path, mod: ActiveMod, payload: ByteArray): Path {
        writeZip(path, mapOf("META-INF/mods.toml" to "[[mods]]\nmodId=\"${mod.modId}\"\n".toByteArray(),
            "data/fixture/payload.txt" to payload))
        check(jarDeclaresMod(path, mod.modId))
        return path
    }

    @Test fun `ordinary inventory requires actual accepted JAR bytes on each intended side`() {
        val normal = fixtureJar(root.resolve("normal.jar"), ordinary, byteArrayOf(1))
        val changed = fixtureJar(root.resolve("same-id.jar"), ordinary, byteArrayOf(2))
        val clientOnly = fixtureJar(root.resolve("particles.jar"), particle, byteArrayOf(3))
        val built = listOf(BuiltMod(ordinary, "fixture", normal, Hashes.sha256(normal), "rebuilt"),
            BuiltMod(particle, "fixture", clientOnly, Hashes.sha256(clientOnly), "bundled-input"))
        val original = Files.readAllBytes(normal)
        val particles = Files.readAllBytes(clientOnly)
        val client = root.resolve("client.zip"); val server = root.resolve("server.zip")
        val clientFiles = mapOf("overrides/mods/${ordinary.artifact}" to original, "overrides/mods/${particle.artifact}" to particles)
        val serverFiles = mapOf("good-content-server/mods/${ordinary.artifact}" to original)
        fun verify(clientInputs: Map<String, ByteArray>, serverInputs: Map<String, ByteArray>): List<ArchiveMember> {
            writeZip(client, clientInputs); writeZip(server, serverInputs)
            return validateOrdinaryReleaseMembers(CandidatePair(root, client, server, Hashes.sha256(client), Hashes.sha256(server)), built)
        }
        assertEquals(3, verify(clientFiles, serverFiles).size)
        for (side in listOf("client", "server")) {
            val different = Files.readAllBytes(changed)
            val error = assertThrows(IllegalArgumentException::class.java) {
                if (side == "client") verify(clientFiles + ("overrides/mods/${ordinary.artifact}" to different), serverFiles)
                else verify(clientFiles, serverFiles + ("good-content-server/mods/${ordinary.artifact}" to different))
            }
            assertTrue(error.message!!.contains("$side/${ordinary.artifact}"))
        }
        assertTrue(assertThrows(IllegalArgumentException::class.java) {
            verify(clientFiles, serverFiles + ("good-content-server/mods/${particle.artifact}" to particles))
        }.message!!.contains("client particle mod on server"))
        assertTrue(assertThrows(IllegalArgumentException::class.java) {
            verify(clientFiles, mapOf("unexpected/mods/${ordinary.artifact}" to original))
        }.message!!.contains("placement differs"))
    }

    @Test fun `metadata annotation recompresses deflated data and preserves stored entry bytes`() {
        val input = root.resolve("recompressed.jar")
        val deflated = ByteArray(32_768) { (it % 13).toByte() }
        val stored = byteArrayOf(1, 3, 5, 7)
        JarOutputStream(Files.newOutputStream(input)).use { jar ->
            jar.setLevel(Deflater.NO_COMPRESSION)
            jar.putNextEntry(JarEntry("deflated")); jar.write(deflated); jar.closeEntry()
            jar.putNextEntry(JarEntry("stored").apply {
                method = ZipEntry.STORED; size = stored.size.toLong(); compressedSize = size
                crc = CRC32().also { it.update(stored) }.value
            })
            jar.write(stored); jar.closeEntry()
        }
        val initialSize = JarFile(input.toFile()).use { it.getJarEntry("deflated").compressedSize }
        annotateJar(input, ordinary, "unit-commit", "unit-fingerprint")
        JarFile(input.toFile()).use { jar ->
            val compressed = jar.getJarEntry("deflated")
            assertTrue(compressed.compressedSize < initialSize)
            assertArrayEquals(deflated, jar.getInputStream(compressed).use { it.readAllBytes() })
            val unchanged = jar.getJarEntry("stored")
            assertEquals(ZipEntry.STORED, unchanged.method)
            assertEquals(stored.size.toLong(), unchanged.compressedSize)
            assertArrayEquals(stored, jar.getInputStream(unchanged).use { it.readAllBytes() })
        }
        assertEquals("unit-commit", readSourceCommit(input, ordinary))
    }

    @Test fun `Underwater City uses its reobfuscating jar target and a unique run work root`() {
        val repository = root.resolve("source")
        val evidence = root.resolve("fresh-id/release")
        val underwater = ActiveMod("underwater-city-dimension", "underwater_city", "underwater-city-dimension-0.1.0.jar", listOf("verifyGeneration"))
        val invocation = runtimeJarBuild(repository, evidence, underwater)
        assertEquals("jar", invocation.task)
        assertEquals(repository.resolve("build/libs/${underwater.artifact}"), invocation.output)
        assertEquals(mapOf("ABYSSAL_WORK_ROOT" to evidence.resolve("abyssal-runtime").toString()), invocation.environment)
        assertNotEquals(invocation.environment, runtimeJarBuild(repository, root.resolve("other-id/release"), underwater).environment)
        assertEquals(RuntimeJarBuild("stageRuntimeJar", repository.resolve("build/libs/${ordinary.artifact}"), emptyMap()),
            runtimeJarBuild(repository, evidence, ordinary))
        assertFalse(Files.exists(evidence))
    }
}
