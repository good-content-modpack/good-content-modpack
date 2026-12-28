package com.goodcontent.tests

import com.goodcontent.tests.release.validateSmokeEvidence
import com.goodcontent.tests.release.requireAmbientAttributionEnabled
import com.goodcontent.tests.release.validateOverworldTeleSoakReceipt
import com.goodcontent.tests.release.releaseDirectories
import com.goodcontent.tests.release.locateNewRelease
import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import org.junit.jupiter.api.Assertions.assertDoesNotThrow
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertArrayEquals
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Tag
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path
import java.nio.file.attribute.FileTime
import java.time.Instant
import java.time.Duration

@Tag("fast")
class ReleaseResultGateTest {
    @TempDir lateinit var root: Path
    private val mapper = jacksonObjectMapper()

    private fun pair(): CandidatePair {
        val client = Files.writeString(root.resolve("client.zip"), "client fixture")
        val server = Files.writeString(root.resolve("server.zip"), "server fixture")
        return CandidatePair(root, client, server, Hashes.sha256(client), Hashes.sha256(server))
    }

    private fun evidence(pair: CandidatePair, run: String = "fresh", status: String = "passed", tier: String = "smoke"): Path =
        root.resolve("run.json").also {
            mapper.writeValue(it.toFile(), mapOf("run_id" to run, "status" to status, "tier" to tier,
                "candidates" to pair.document()))
            if (tier == "smoke") {
                for (side in listOf("client", "server")) Files.writeString(root.resolve("$side.log"),
                    "[INFO] Loaded 13/13 KubeJS startup scripts in 0.205 s with 0 errors and 0 warnings\n")
            }
        }

    private fun release(name: String): Path {
        val directory = root.resolve("dist/$name")
        Files.createDirectories(directory.resolve("client"))
        Files.createDirectories(directory.resolve("server"))
        Files.writeString(directory.resolve("client/good-content.zip"), "client-$name")
        Files.writeString(directory.resolve("server/good-content.zip"), "server-$name")
        return directory.toAbsolutePath()
    }

    @Test fun freshSelectionRetainsAndNeverSelectsOlderReleases() {
        val old = release("older")
        val partial = Files.createDirectories(root.resolve("dist/previous-failed"))
        Files.writeString(partial.resolve("failure.log"), "retained")
        val previous = releaseDirectories(root)
        val fresh = release("new")
        val selected = locateNewRelease(root, previous)
        assertEquals(fresh.resolve("client/good-content.zip"), selected.client)
        assertEquals("client-older", Files.readString(old.resolve("client/good-content.zip")))
        assertEquals("retained", Files.readString(partial.resolve("failure.log")))
    }

    @Test fun freshSelectionRejectsNoNewPartialAndAmbiguousOutputs() {
        release("older")
        val previous = releaseDirectories(root)
        assertThrows(IllegalArgumentException::class.java) { locateNewRelease(root, previous) }
        val partial = Files.createDirectories(root.resolve("dist/new/client"))
        Files.writeString(partial.resolve("good-content.zip"), "partial")
        assertThrows(IllegalArgumentException::class.java) { locateNewRelease(root, previous) }
        release("new")
        release("another-new")
        assertThrows(IllegalArgumentException::class.java) { locateNewRelease(root, previous) }
    }

    @Test fun distantHorizonsResolvesOnBothSides() {
        val repo = Path.of(System.getProperty("bc.repo.root"))
        val descriptor = "mods/distant-horizons.pw.toml"
        val manifest = Files.readString(repo.resolve(descriptor))
        val fixture = Files.writeString(root.resolve("fixture.jar"), "DH fixture")
        Files.createDirectories(root.resolve("mods"))
        // Keep the real filename and side; replace only the download with an offline fixture.
        Files.writeString(root.resolve(descriptor), manifest.substringBefore("[download]") + """
            [download]
            url = "${fixture.toUri()}"
            hash-format = "sha256"
            hash = "${Hashes.sha256(fixture)}"
        """.trimIndent())
        for (side in listOf("client", "server")) {
            val target = root.resolve(side)
            val log = root.resolve("$side.log")
            ManagedProcess("dh-$side", listOf("bash", repo.resolve("package.sh").toString(), "resolve",
                root.toString(), target.toString(), side), root, log,
                mapOf("BC_PACKAGE_ARTIFACT_CACHE" to root.resolve("cache").toString())).use {
                assertEquals(0, it.waitForExit(Duration.ofSeconds(10))) { Files.readString(log) }
            }
            val jar = Files.list(target.resolve("mods")).use { it.toList().single() }
            assertArrayEquals(Files.readAllBytes(fixture), Files.readAllBytes(jar), side)
        }
    }

    @Test fun actualPackagerFailureCannotPrunePreviousArtifactsOrEvidence() {
        val repo = Path.of(System.getProperty("bc.repo.root"))
        Files.copy(repo.resolve("package.sh"), root.resolve("package.sh"))
        Files.writeString(root.resolve("pack.toml"), "name = \"fixture\"\nversion = \"build-1\"\n")
        val old = release("build-1")
        val original = Files.readAllBytes(old.resolve("client/good-content.zip"))
        val partial = Files.createDirectories(root.resolve("dist/previous-failed"))
        Files.writeString(partial.resolve("failure.log"), "retain on failure")
        val loot = Files.createDirectories(root.resolve("scripts/loot"))
        // No loot payload in this fixture; exercise the real artifact preflight with an empty manifest tree.
        Files.writeString(loot.resolve("__main__.py"), "import sys\nassert sys.argv[1:] == ['check']\n")
        Files.copy(repo.resolve("scripts/package_artifact_inputs.py"), root.resolve("scripts/package_artifact_inputs.py"))
        Files.createDirectories(root.resolve("mods"))
        val bin = Files.createDirectories(root.resolve("bin"))
        val stub = Files.writeString(bin.resolve("packwiz"), "#!/bin/sh\nprintf 'fixture-packwiz\n' >&2\nexit 71\n")
        assertTrue(stub.toFile().setExecutable(true) && Files.isExecutable(stub), "Packwiz fixture is not executable")
        val log = root.resolve("packager.log")
        val guard = "[[ \$(command -v packwiz) == \"\$1\" ]] || { echo 'wrong Packwiz resolved' >&2; exit 72; }; exec bash \"\$2\" dist"
        ManagedProcess("packager-fixture", listOf("bash", "-c", guard, "fixture", stub.toString(), root.resolve("package.sh").toString()), root,
            log, mapOf("PATH" to "$bin:${System.getenv("PATH")}")).use {
            assertEquals(71, it.waitForExit(Duration.ofSeconds(10))) { Files.readString(log) }
        }
        assertTrue(Files.readString(log).contains("fixture-packwiz"))
        assertArrayEquals(original, Files.readAllBytes(old.resolve("client/good-content.zip")))
        assertEquals("server-build-1", Files.readString(old.resolve("server/good-content.zip")))
        assertEquals("retain on failure", Files.readString(partial.resolve("failure.log")))
    }

    @Test fun matchingFreshSmokeAuthorizesExactPair() {
        val pair = pair()
        val started = Instant.now().minusSeconds(1)
        assertDoesNotThrow { validateSmokeEvidence(evidence(pair), "fresh", pair, started) }
    }

    @Test fun bothSidesRequireCleanKubeJsStartup() {
        val pair = pair()
        for (side in listOf("client", "server")) for (summary in listOf("",
            "Loaded 12/13 KubeJS startup scripts in 0.361 s with 1 errors and 0 warnings",
            "Loaded 12/13 KubeJS startup scripts in 0.361 s with 0 errors and 0 warnings",
            "Loaded 13/13 KubeJS startup scripts in 0.361 s with 1 errors and 0 warnings")) {
            val receipt = evidence(pair)
            Files.writeString(root.resolve("$side.log"), summary)
            assertThrows(IllegalArgumentException::class.java) { validateSmokeEvidence(receipt, "fresh", pair, Instant.EPOCH) }
        }
    }

    @Test fun aCleanStartupDoesNotExcuseAnAbortedRecipeCallback() {
        val pair = pair()
        val receipt = evidence(pair)
        Files.writeString(root.resolve("server.log"),
            "[main/ERROR] [KubeJS Server/]: processing/metal_stock.js#46: Error in 'ServerEvents.recipes': TypeError\n",
            java.nio.file.StandardOpenOption.APPEND)
        val failed = assertThrows(IllegalArgumentException::class.java) {
            validateSmokeEvidence(receipt, "fresh", pair, Instant.EPOCH)
        }
        assertTrue(failed.message.orEmpty().contains("KubeJS recipe callback failed"))
    }

    @Test fun emiRecipeScreenMixinWarningCannotAuthorizeSmoke() {
        val pair = pair()
        val receipt = evidence(pair)
        Files.writeString(root.resolve("client.log"),
            "[12:00:00] [Thread-35] [WARN] Mixin apply failed cross_mod_fixes.mixins.json:emi.RecipeScreenMixin -> dev.emi.emi.screen.RecipeScreen\n")
        assertThrows(IllegalArgumentException::class.java) {
            validateSmokeEvidence(receipt, "fresh", pair, Instant.EPOCH)
        }
        Files.delete(root.resolve("client.log"))
        assertThrows(IllegalArgumentException::class.java) {
            validateSmokeEvidence(receipt, "fresh", pair, Instant.EPOCH)
        }
    }

    @Test fun kubeJsEmptyRecipeOutputOrMissingRawServerLogCannotAuthorizeSmoke() {
        val pair = pair()
        val receipt = evidence(pair)
        Files.writeString(root.resolve("server.log"),
            "[19:58:39] [main/ERROR] [KubeJS Server/]: progression/80_tech_palette.js#68: " +
                "Failed to create recipe for type 'kubejs:shaped': ItemStack 'result' can't be empty!\n")
        val malformed = assertThrows(IllegalArgumentException::class.java) {
            validateSmokeEvidence(receipt, "fresh", pair, Instant.EPOCH)
        }
        assertTrue(malformed.message.orEmpty().contains("KubeJS recipe has an empty result"))
        Files.delete(root.resolve("server.log"))
        val missing = assertThrows(IllegalArgumentException::class.java) {
            validateSmokeEvidence(receipt, "fresh", pair, Instant.EPOCH)
        }
        assertTrue(missing.message.orEmpty().contains("raw Smoke server log is missing"))
    }

    @Test fun ambientRateDisabledWarningCannotAuthorizeSmoke() {
        val pair = pair()
        val receipt = evidence(pair)
        Files.writeString(root.resolve("server.log"),
            "[Server thread/WARN] [AmbientRateSeam/]: Ambient rate attribution disabled: " +
                "unknown/interleaved WORLD: InventoryItemsTempModifier\n")
        val rejected = assertThrows(IllegalArgumentException::class.java) {
            validateSmokeEvidence(receipt, "fresh", pair, Instant.EPOCH)
        }
        assertTrue(rejected.message.orEmpty().contains("ambient temperature rate attribution disabled"))
    }

    @Test fun ambientRateWarningsInAnyNativeTierCannotAuthorizeRelease() {
        val serverLog = root.resolve("server.log")
        Files.writeString(serverLog, "[Server thread/WARN] Ambient rate attribution disabled: duplicate ambient RATE modifiers\n")
        val rejected = assertThrows(IllegalArgumentException::class.java) {
            requireAmbientAttributionEnabled(serverLog)
        }
        assertTrue(rejected.message.orEmpty().contains("ambient temperature rate attribution disabled"))
        Files.writeString(serverLog, "[Server thread/INFO] native source and ambient probes intact\n")
        assertDoesNotThrow { requireAmbientAttributionEnabled(serverLog) }
        Files.delete(serverLog)
        assertThrows(IllegalArgumentException::class.java) { requireAmbientAttributionEnabled(serverLog) }
        System.getenv("BC_VALIDATE_TELE_AMBIENT_DISABLED")?.let { prior ->
            assertThrows(IllegalArgumentException::class.java) {
                requireAmbientAttributionEnabled(Path.of(prior))
            }
        }
    }

    private fun replay(path: Path) {
        val absolute = path.toAbsolutePath().normalize()
        val receipt = mapper.readTree(absolute.toFile())
        val candidates = receipt.path("candidates")
        fun field(owner: com.fasterxml.jackson.databind.JsonNode, name: String): String =
            requireNotNull(owner.path(name).textValue()?.takeIf { it.isNotBlank() }) { "Smoke replay requires textual $name" }
        fun digest(name: String): String = field(candidates, name).also {
            require(it.matches(Regex("[a-f0-9]{64}"))) { "Smoke replay requires a SHA-256 digest for $name" }
        }
        val run = field(receipt, "run_id")
        val pair = CandidatePair(absolute.parent, Path.of(field(candidates, "client")), Path.of(field(candidates, "server")),
            digest("client_sha256"), digest("server_sha256"))
        validateSmokeEvidence(absolute, run, pair, Instant.EPOCH)
    }

    @Test fun replayNormalizesRelativePathAndRejectsMissingIdentity() {
        val path = evidence(pair())
        val relative = Path.of("").toAbsolutePath().relativize(path)
        assertDoesNotThrow { replay(relative) }
        val original = mapper.readTree(path.toFile()) as com.fasterxml.jackson.databind.node.ObjectNode
        for (field in listOf("run_id", "client", "server", "client_sha256", "server_sha256")) {
            val modified = original.deepCopy()
            val owner = if (field == "run_id") modified else modified.path("candidates") as com.fasterxml.jackson.databind.node.ObjectNode
            owner.remove(field)
            mapper.writeValue(path.toFile(), modified)
            val error = assertThrows(IllegalArgumentException::class.java) { replay(relative) }
            assertTrue(error.message.orEmpty().contains(field))
        }
    }

    @Test fun suppliedExactArtifactSmokeEvidenceCanBeRecheckedReadOnly() {
        val good = System.getenv("BC_VALIDATE_SMOKE_GOOD") ?: return
        val bad = System.getenv("BC_VALIDATE_SMOKE_BAD") ?: return
        assertDoesNotThrow { replay(Path.of(good)) }
        val rejected = assertThrows(IllegalArgumentException::class.java) { replay(Path.of(bad)) }
        assertTrue(rejected.message.orEmpty().contains("KubeJS recipe has an empty result"))
        System.getenv("BC_VALIDATE_SMOKE_AMBIENT_DISABLED")?.let { prior ->
            val ambient = assertThrows(IllegalArgumentException::class.java) { replay(Path.of(prior)) }
            assertTrue(ambient.message.orEmpty().contains("ambient temperature rate attribution disabled"))
        }
    }

    @Test fun missingFailedWrongRunAndWrongTierCannotAuthorize() {
        val pair = pair()
        val started = Instant.now().minusSeconds(1)
        assertThrows(IllegalArgumentException::class.java) {
            validateSmokeEvidence(root.resolve("missing.json"), "fresh", pair, started)
        }
        listOf(Triple("fresh", "failed", "smoke"), Triple("old", "passed", "smoke"),
            Triple("fresh", "passed", "overworld-tele-soak")).forEach { (run, status, tier) ->
            assertThrows(IllegalArgumentException::class.java) {
                validateSmokeEvidence(evidence(pair, run, status, tier), "fresh", pair, started)
            }
        }
    }

    @Test fun overworldTeleSoakCannotBorrowSmokeEvidence() {
        val pair = pair()
        val started = Instant.now().minusSeconds(1)
        assertThrows(IllegalArgumentException::class.java) {
            validateOverworldTeleSoakReceipt(evidence(pair), "fresh", pair, started)
        }
        assertThrows(IllegalArgumentException::class.java) {
            validateSmokeEvidence(evidence(pair, tier = "overworld-tele-soak"), "fresh", pair, started, "overworld-tele-soak")
        }
    }

    @Test fun staleEvidenceCannotAuthorize() {
        val pair = pair()
        val path = evidence(pair)
        Files.setLastModifiedTime(path, FileTime.from(Instant.EPOCH))
        assertThrows(IllegalArgumentException::class.java) { validateSmokeEvidence(path, "fresh", pair, Instant.now()) }
    }

    @Test fun changedHashOrDifferentArtifactPathCannotAuthorize() {
        val pair = pair()
        val path = evidence(pair)
        val alternate = Files.writeString(root.resolve("alternate.zip"), "client fixture")
        assertThrows(IllegalArgumentException::class.java) {
            validateSmokeEvidence(path, "fresh", pair.copy(client = alternate), Instant.EPOCH)
        }
        Files.writeString(pair.client, "changed after Smoke")
        assertThrows(IllegalArgumentException::class.java) { validateSmokeEvidence(path, "fresh", pair, Instant.EPOCH) }
    }
}
