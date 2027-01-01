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

    @Test fun `city launchers affect verification but the shared path resolver also affects production`() {
        val city = root.resolve("underwater-city-dimension")
        val scripts = Files.createDirectories(city.resolve("scripts"))
        val production = productionFingerprint(city)
        for (name in listOf("gradle_isolated.sh", "locked_gradle.py")) {
            val verification = sourceVerificationFingerprint(city)
            Files.writeString(scripts.resolve(name), "test launcher")
            assertNotEquals(verification, sourceVerificationFingerprint(city))
            assertEquals(production, productionFingerprint(city))
        }
        Files.writeString(scripts.resolve("work_paths.py"), "used during Gradle configuration")
        assertNotEquals(production, productionFingerprint(city))
    }

    @Test fun `City fixture startup settings and their test are not shipping Forge settings`() {
        val city = Files.createDirectories(root.resolve("underwater-city-dimension"))
        val production = productionFingerprint(city)
        for (path in listOf("harness/config/fml.toml", "scripts/test_evidence_retention.py",
            "scripts/synthetic_case.py", "scripts/test_restart.py", "scripts/test_metropolis_captures.py",
            "scripts/test_metropolis_journey.py", "scripts/test_metropolis_native.py")) {
            val verification = sourceVerificationFingerprint(city)
            Files.createDirectories(city.resolve(path).parent)
            Files.writeString(city.resolve(path), "fixture only")
            assertNotEquals(verification, sourceVerificationFingerprint(city))
            assertEquals(production, productionFingerprint(city))
        }
        Files.createDirectories(city.resolve("src/main/resources/config"))
        Files.writeString(city.resolve("src/main/resources/config/fml.toml"), "maxThreads = 1")
        assertNotEquals(production, productionFingerprint(city))
    }

    @Test fun `seasonal chunk cleanup belongs only to the four separate fixture sources`() {
        val repo = Files.createDirectories(root.resolve("dynamic-trees-and-serene-seasons-seasonal-foliage"))
        val production = productionFingerprint(repo)
        for ((tree, test) in listOf("chunk" to "Chunk", "chunk" to "InverseChunk", "native" to "Damage", "safety" to "Safety")) {
            val before = sourceVerificationFingerprint(repo)
            val folder = Files.createDirectories(repo.resolve("src/${tree}Fixture/java/com/goodcontent/seasonalfoliage/gametest"))
            Files.writeString(folder.resolve("Seasonal${test}GameTests.java"), "fixture")
            assertEquals(production, productionFingerprint(repo))
            assertNotEquals(before, sourceVerificationFingerprint(repo))
        }
        Files.writeString(Files.createDirectories(repo.resolve("src/main/java")).resolve("SeasonalChunkGameTests.java"), "shipping")
        assertNotEquals(production, productionFingerprint(repo))
    }

    @Test fun `transmission spawn readiness belongs to the native run only`() {
        val repo = Files.createDirectories(root.resolve("create-transmission-losses"))
        val production = productionFingerprint(repo)
        for (path in listOf("gradle/native-gametest-fixture.gradle", "src/gametest/java/SpawnReadinessGameTests.java")) {
            val before = sourceVerificationFingerprint(repo)
            Files.createDirectories(repo.resolve(path).parent)
            Files.writeString(repo.resolve(path), "test fixture")
            assertNotEquals(before, sourceVerificationFingerprint(repo))
            assertEquals(production, productionFingerprint(repo))
        }
        Files.writeString(repo.resolve("gradle/runtime.gradle"), "shipping")
        assertNotEquals(production, productionFingerprint(repo))
    }

    @Test fun `native lighting probes invalidate verification but not production or unrelated files`() {
        val spices = root.resolve("farmers-delight-and-dynamic-trees-spices-sauces-and-seasoning")
        val fixture = Files.createDirectories(spices.resolve("src/nativeFixture/java/com/goodcontent/spicesandseasoning"))
        val production = productionFingerprint(spices)
        for (path in listOf("cultivation/CultivationGameTests.java", "tree/TreeEcologyNativeSupport.java",
            "runtime/SpiceRuntimeGameTests.java")) {
            val before = sourceVerificationFingerprint(spices)
            Files.createDirectories(fixture.resolve(path).parent)
            Files.writeString(fixture.resolve(path), "test-only probe")
            assertNotEquals(before, sourceVerificationFingerprint(spices))
            assertEquals(production, productionFingerprint(spices))
        }
        val beforeTemplate = sourceVerificationFingerprint(spices)
        val structures = Files.createDirectories(spices.resolve("src/nativeFixture/resources/data/spices_and_seasoning/structures"))
        Files.writeString(structures.resolve("tree_ecology.nbt"), "fixture only")
        assertNotEquals(beforeTemplate, sourceVerificationFingerprint(spices))
        assertEquals(production, productionFingerprint(spices))
        Files.writeString(fixture.resolve("Unreviewed.java"), "unknown")
        assertNotEquals(production, productionFingerprint(spices))
    }

    @Test fun `only exact rebuilt equivalents retain the old contingent label`() {
        fun build(name: String, value: Int, pt: String, prior: Path? = null): String {
            val jar = root.resolve(name)
            writeZip(jar, mapOf("META-INF/mods.toml" to "[[mods]]\nmodId=\"fixture\"\ndisplayName=\"Owned\"\n".toByteArray(),
                "payload" to byteArrayOf(value.toByte())))
            return stampRuntime(jar, ordinary, "commit", "fingerprint", pt, prior).also { assertEquals(Hashes.sha256(jar), it) }
        }
        val previous = build("old", 1, "0.1.0")
        val baseline = root.resolve("old")
        assertEquals(previous, build("same", 1, "0.1.1", baseline))
        assertNotEquals(previous, build("direct", 1, "0.1.1"))
        assertEquals(build("forced", 2, "0.1.1"), build("changed", 2, "0.1.1", baseline))
        assertEquals(previous, Hashes.sha256(baseline))
    }

    @Test fun `PT versions only change provenance and preserve the entire Forge descriptor`() {
        val descriptor = listOf("displayName=\"Top\"", "[[mods]]", "modId=\"fixture\"", "version=\"1.3.1\"",
            "displayName = \"Owned Mod\"", "[[dependencies.fixture]]", "versionRange=\"[47,)\"",
            "[[mods]]", "modId=\"extra\"", "displayName=\"Companion\"").joinToString("\r\n")
        val jar = root.resolve("label.jar")
        writeZip(jar, mapOf("META-INF/mods.toml" to descriptor.toByteArray()))
        fun stamp(version: String): String {
            annotateJar(jar, ordinary, "commit", "fingerprint", version)
            JarFile(jar.toFile()).use { input ->
                assertArrayEquals(descriptor.toByteArray(), input.getInputStream(input.getJarEntry("META-INF/mods.toml")).readBytes())
                val metadata = java.util.Properties()
                input.getInputStream(input.getJarEntry("META-INF/better-content-source.properties")).use { metadata.load(it) }
                assertEquals(version, metadata.getProperty("pt_version"))
                assertEquals("PT $version", metadata.getProperty("pt_display"))
            }
            return Hashes.sha256(jar)
        }
        val first = stamp("0.3.1")
        assertEquals(first, stamp("0.3.1"))
        assertNotEquals(first, stamp("0.4.0"))
        for (suffix in listOf(" [PT 0.3.1]", " [0.3.1]", " v0.3.1", " 1.2")) {
            assertThrows(IllegalStateException::class.java) { validateModName(descriptor.replace("Owned Mod", "Owned Mod$suffix"), "fixture") }
        }
        assertThrows(IllegalStateException::class.java) { validateModName(descriptor, "missing") }
        assertThrows(IllegalStateException::class.java) { validateModName(descriptor + "\n" + descriptor, "fixture") }
    }

    @Test fun `annotation ignores archive order and clocks but binds payload and source identity`() {
        fun stamp(name: String, reverse: Boolean, payload: Int = 1, commit: String = "abc"): String {
            val input = root.resolve(name)
            val members = listOf("z", JarFile.MANIFEST_NAME, "a")
            JarOutputStream(Files.newOutputStream(input)).use { jar ->
                for (member in if (reverse) members.reversed() else members) {
                    jar.putNextEntry(JarEntry(member).apply {
                        lastModifiedTime = java.nio.file.attribute.FileTime.fromMillis(if (reverse) 0 else 1700000000000L)
                    })
                    if (member == JarFile.MANIFEST_NAME) jar.write("Manifest-Version: 1.0\r\n\r\n".toByteArray())
                    else jar.write(payload)
                    jar.closeEntry()
                }
            }
            annotateJar(input, ordinary, commit, "fingerprint")
            val hash = Hashes.sha256(input)
            JarFile(input.toFile()).use { assertEquals(JarFile.MANIFEST_NAME, it.entries().nextElement().name) }
            annotateJar(input, ordinary, commit, "fingerprint")
            assertEquals(hash, Hashes.sha256(input))
            return hash
        }
        val hash = stamp("one.jar", false)
        assertEquals(hash, stamp("two.jar", true))
        assertNotEquals(hash, stamp("changed.jar", true, payload = 2))
        assertNotEquals(hash, stamp("other.jar", true, commit = "def"))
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
