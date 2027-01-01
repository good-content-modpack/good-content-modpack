package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.CleanupMode
import org.junit.jupiter.api.io.TempDir
import java.nio.file.Files
import java.nio.file.Path
import java.time.Duration
import java.util.zip.ZipEntry
import java.util.zip.ZipOutputStream

class SessionLifecycleTest {
    @Test fun qualificationPinsTerrainAndRejectsEvenIdenticalStressOverrides() {
        for (tier in SessionTier.entries) {
            val normal = SessionRequest(tier)
            assertEquals(if (tier.isTeleSoak) 1202216959740577874L else 424242L, normal.worldSeed)
            assertFalse(normal.diagnostic(replay = false, validating = true))
            if (tier == SessionTier.INDUSTRIAL_HEAT) {
                assertThrows(IllegalArgumentException::class.java) { normal.copy(stressSeed = 7) }
                continue
            }
            for (seed in listOf(normal.worldSeed, Long.MIN_VALUE)) {
                val stress = normal.copy(stressSeed = seed)
                assertEquals(seed, stress.worldSeed)
                assertTrue(stress.diagnostic(replay = false, validating = false))
                assertThrows(IllegalArgumentException::class.java) { stress.diagnostic(replay = false, validating = true) }
                assertThrows(IllegalArgumentException::class.java) { stress.diagnostic(replay = true, validating = false) }
            }
        }
    }

    @Test fun disposableClientLimitsDhBeforeDefaultsAreGenerated() {
        val input = "_version = 6\n[common.logging.warning]\nshowGarbageCollectorWarning = false\n"
        val expected = input + "\n[common.multiThreading]\nnumberOfThreads = 1\n" +
            "\n[common.worldGenerator]\ngeneratorPlan = \"DISABLED\"\n"
        assertEquals(expected, sessionClientDhOptions(input))
        assertEquals(expected, sessionClientDhOptions(expected))
    }

    @Test fun disposableClientLimitsBothDhSchemasWithoutChangingRenderingOrRequestLimits() {
        val keep = "\ttransparency = \"DISABLED\"\n\tmaxGenerationRequestDistance = 16\n# generatorPlan = \"CHUNKS_ONLY\""
        for (mode in listOf("SURFACE_THEN_CHUNKS", "SURFACE_ONLY", "CHUNKS_ONLY", "DISABLED")) {
            val input = "\t\tgeneratorPlan = \"$mode\"\n\tnumberOfThreads = 6\n$keep"
            val expected = "\t\tgeneratorPlan = \"DISABLED\"\n\tnumberOfThreads = 1\n$keep"
            assertEquals(expected, sessionClientDhOptions(input))
            assertEquals(expected, sessionClientDhOptions(expected))
        }
        assertEquals("enableDistantGeneration = false", sessionClientDhOptions("enableDistantGeneration = true"))
    }

    private class Clock : SessionClock {
        var now = 0L
        override fun nanos() = now
        override fun sleep(duration: Duration) { now += duration.toNanos() }
    }
    private class Driver(val clock: Clock, val failAt: String? = null) : SessionDriver, DimensionFontDriver {
        val calls = mutableListOf<String>()
        var verifiedAt = -1L
        var disconnectedAt = -1L
        private fun action(name: String) { calls += name; check(name != failAt) { "failed $name" } }
        override fun testDimensionFonts() = action("dimension-fonts")
        override fun startServer() = action("start")
        override fun awaitServerReady() { action("ready"); clock.now += Duration.ofMinutes(3).toNanos() }
        override fun startClients(heatPhase: String?) { assertNull(heatPhase); action("launch") }
        override fun awaitClientJoined() { action("joined"); clock.now += Duration.ofMinutes(2).toNanos() }
        override fun heartbeat() { action("heartbeat"); if (verifiedAt < 0) verifiedAt = clock.now }
        override fun ensureConnected() { action("connected") }
        override fun disconnectClient() { action("disconnect"); disconnectedAt = clock.now }
        override fun saveAndStopServer() = action("save-stop")
        override fun validate() = action("validate")
    }

    @Test fun smokeIsOneLifecycleWithoutFeatureScenarios() {
        val clock = Clock(); val driver = Driver(clock)
        runLifecycle(SessionRequest(SessionTier.SMOKE), driver, clock)
        assertEquals(listOf("start", "launch", "ready", "joined", "heartbeat", "connected", "disconnect", "save-stop", "validate"), driver.calls)
        assertEquals(driver.verifiedAt, driver.disconnectedAt)
    }

    @Test fun fontSuiteRunsBeforeDisconnectAndPropagatesScenarioFailure() {
        val clock = Clock(); val request = SessionRequest(SessionTier.DIMENSION_FONTS)
        val driver = Driver(clock)
        runLifecycle(request, driver, clock)
        assertEquals(listOf("start", "launch", "ready", "joined", "heartbeat", "dimension-fonts", "disconnect", "save-stop", "validate"), driver.calls)
        val failed = Driver(clock, "dimension-fonts")
        assertThrows(IllegalStateException::class.java) { runLifecycle(request, failed, clock) }
        assertFalse("validate" in failed.calls)
    }

    @Test fun serverListRequiresCompleteStatusForTheFixtureProtocol() {
        fun frame(protocol: Int): ByteArray {
            val json = """{"version":{"protocol":$protocol},"description":"${"x".repeat(200)}"}""".toByteArray()
            return byteArrayOf(0, (json.size or 128).toByte(), 1) + json
        }
        val good = frame(763)
        validateServerList(good)
        assertThrows(IllegalStateException::class.java) { validateServerList(good.copyOf(good.size - 1)) }
        assertThrows(IllegalStateException::class.java) { validateServerList(frame(762)) }
        assertThrows(IllegalStateException::class.java) { validateServerList(good.apply { this[0] = 1 }) }
    }

    @Test fun fontPadClearsHighSpawnAndLeavesFourBlocksForTheFont() {
        assertEquals(300, DimensionFonts.padY(71.0))
        assertEquals(335, DimensionFonts.padY(303.0))
        assertEquals(336, DimensionFonts.padY(303.5))
        assertEquals(507, DimensionFonts.padY(485.0))
    }

    @Test fun fontSuiteRejectsMissingExtraOrDuplicateLiveRoutes() {
        val roster = "nether=0.3333, aether=0.3333, bumblezone=0.3333"
        DimensionFonts.requireAudit(roster)
        DimensionFonts.requireAudit("nether=0,3333, aether=0,3333, bumblezone=0,3333")
        DimensionFonts.requireAudit("nether=٠٫٣٣٣٣, aether=٠٫٣٣٣٣, bumblezone=٠٫٣٣٣٣")
        for (invalid in listOf("none", roster.substringBeforeLast(", "), "$roster, end=0.0001", "$roster, nether=0.3333"))
            assertThrows(IllegalArgumentException::class.java) { DimensionFonts.requireAudit(invalid) }
    }

    @Test fun aetherPreparationCanOnlyContinueTheSameRunAndCannotStandInForEntry() {
        val id = java.util.UUID.randomUUID()
        val preparing = "BC_FONT_HARNESS_PREPARING player=P template=aether run=$id"
        val entered = "BC_FONT_HARNESS_ENTER player=P template=aether origin=BlockPos{x=-72, y=301, z=46}"
        val commands = mutableListOf<String>()
        var waits = 0
        val result = DimensionFonts.enter("aether", "P", { waits++ }) { cmd, pattern ->
            commands.add(cmd)
            requireNotNull(pattern.find(if (commands.size < 3) preparing else entered))
        }
        assertEquals(2, waits)
        assertEquals(listOf("harness_enter aether", "harness_continue $id", "harness_continue $id"), commands)
        assertEquals(listOf("-72", "301", "46"), result.groupValues.slice(1..3))
        assertThrows(IllegalStateException::class.java) {
            DimensionFonts.enter("aether", "P", {}) { command, pattern ->
                requireNotNull(pattern.find(if (command.startsWith("harness_enter")) preparing
                    else preparing.replace(id.toString(), java.util.UUID.randomUUID().toString())))
            }
        }
        DimensionFonts.enter("nether", "P", { error("unexpected delay") }) { _, pattern ->
            assertNull(pattern.find(preparing))
            requireNotNull(pattern.find(entered.replace("aether", "nether")))
        }
    }

    @Test fun longRunRequiresInstrumentedWorldDriver() {
        val clock = Clock(); val driver = Driver(clock)
        assertThrows(IllegalStateException::class.java) {
            runLifecycle(SessionRequest(SessionTier.OVERWORLD_TELE_SOAK), driver, clock)
        }
        assertEquals(1, driver.calls.count { it == "launch" })
        assertFalse("save-stop" in driver.calls)
    }

    @Test fun lostConnectionFailsInsteadOfReconnectingOrPassing() {
        val clock = Clock(); val driver = Driver(clock, "connected")
        assertThrows(IllegalStateException::class.java) { runLifecycle(SessionRequest(SessionTier.SMOKE), driver, clock) }
        assertEquals(1, driver.calls.count { it == "launch" })
        assertFalse("validate" in driver.calls)
    }

    @Test fun unpublishedServerCannotAdmitAnAlreadyStartedClient() {
        val clock = Clock(); val driver = Driver(clock, "ready")
        assertThrows(IllegalStateException::class.java) { runLifecycle(SessionRequest(SessionTier.SMOKE), driver, clock) }
        assertEquals(listOf("start", "launch", "ready"), driver.calls)
    }

    @Test fun heartbeatAndSaveFailuresCannotPass() {
        for (stage in listOf("heartbeat", "save-stop")) {
            val clock = Clock(); val driver = Driver(clock, stage)
            assertThrows(IllegalStateException::class.java) { runLifecycle(SessionRequest(SessionTier.SMOKE), driver, clock) }
            assertFalse("validate" in driver.calls)
        }
    }

    @Test fun runtimeDurationsAreFixed() {
        for (tier in SessionTier.entries) for (minutes in listOf(-1L, 1L, 60L))
            assertThrows(IllegalArgumentException::class.java) { SessionRequest(tier, minutes) }
        assertEquals(0L, SessionRequest(SessionTier.OVERWORLD_TELE_SOAK).minutes)
        assertEquals(Duration.ofMinutes(10), SessionRequest(SessionTier.OVERWORLD_TELE_SOAK).connectedDuration)
        assertEquals(Duration.ofMinutes(30), SessionRequest(SessionTier.TELE_SOAK).connectedDuration)
    }

    @Test fun loginGateResetsIndependentlyBeforeHeatRestart(@TempDir root: Path) {
        val primary = root.resolve("client"); val peer = root.resolve("heat-peer")
        fun gate(client: Path) = Files.readString(client.resolve("kubejs/config/gc_session_join.json"))
        repeat(2) {
            for (client in listOf(primary, peer)) setSessionJoinPort(client, 0)
            assertEquals("""{"port":0}""", gate(primary))
            setSessionJoinPort(primary, 34567)
            assertEquals("""{"port":34567}""", gate(primary))
            assertEquals("""{"port":0}""", gate(peer))
            setSessionJoinPort(peer, 34567)
            assertEquals(gate(primary), gate(peer))
        }
        assertThrows(IllegalArgumentException::class.java) { setSessionJoinPort(primary, 65536) }
    }

    private fun zip(path: Path, entry: String = "file.txt"): Path {
        path.parent?.let(Files::createDirectories)
        ZipOutputStream(Files.newOutputStream(path)).use { it.putNextEntry(ZipEntry(entry)); it.write("packaged".toByteArray()); it.closeEntry() }
        return path
    }

    @Test fun candidatesAreExplicitAndMutationIsDetected(@TempDir root: Path) {
        val client = zip(root.resolve("c.zip")); val server = zip(root.resolve("s.zip"))
        val pair = CandidateLocator.locate(client, server)
        pair.assertUnchanged()
        Files.writeString(client, "changed")
        assertThrows(IllegalStateException::class.java) { pair.assertUnchanged() }
    }

    @Test fun standaloneCandidateUsesClientParentAndRejectsHardlinkedAlias(@TempDir root: Path) {
        val client = zip(root.resolve("downloaded-client.zip"))
        val server = zip(root.resolve("elsewhere/downloaded-server.zip"))
        assertEquals(root.toRealPath(), CandidateLocator.locate(client, server).release)
        val alias = Files.createLink(root.resolve("aliased-server.zip"), client)
        assertThrows(IllegalArgumentException::class.java) { CandidateLocator.locate(client, alias) }
    }

    @Test fun defaultDiscoveryNeverPairsDifferentReleases(@TempDir root: Path) {
        zip(root.resolve("dist/a/client/good-content.zip")); zip(root.resolve("dist/b/server/good-content.zip"))
        assertThrows(IllegalArgumentException::class.java) { CandidateLocator.locate(root) }
    }

    @Test fun zipTraversalIsRejected(@TempDir root: Path) {
        val archive = zip(root.resolve("unsafe.zip"), "../escaped")
        assertThrows(IllegalArgumentException::class.java) { ZipContracts.extract(archive, root.resolve("extract")) }
        assertFalse(Files.exists(root.resolve("escaped")))
    }

    @Test fun evidenceCannotOverwriteAnEarlierResult(@TempDir root: Path) {
        val pair = CandidateLocator.locate(zip(root.resolve("c.zip")), zip(root.resolve("s.zip")))
        SessionEvidence(root, "unit-run", "smoke", pair).finish(null)
        assertThrows(java.nio.file.FileAlreadyExistsException::class.java) { SessionEvidence(root, "unit-run", "smoke", pair) }
    }

    @Test fun freshLogWindowsUseByteOffsetsAndRejectTruncation(@TempDir root: Path) {
        val log = root.resolve("server.log")
        Files.writeString(log, "old 世界 🐀 Saved the game\n")
        val cursor = LogCursor(log, Files.size(log))
        assertTrue(cursor.poll().lines.isEmpty())
        Files.writeString(log, "new Saved the game\n", java.nio.file.StandardOpenOption.APPEND)
        assertEquals(listOf("new Saved the game"), cursor.poll().lines)
        assertEquals(Files.size(log), cursor.nextOffset)
        Files.writeString(log, "truncated")
        assertThrows(IllegalStateException::class.java) { cursor.poll() }
    }

    @Test fun normalStopRequiresFreshCompleteSaveAndZeroExit(@TempDir root: Path) {
        val marker = "ThreadedAnvilChunkStorage: All dimensions are saved"
        val cases = listOf(
            "printf '%s\\n' '$marker'; exit 0" to true,
            "printf '%s\\n' '$marker'; exit 7" to false,
            "echo 'Saved the game'; exit 0" to false,
            "exit 0" to false,
        )
        cases.forEachIndexed { index, (finish, succeeds) ->
            val log = root.resolve("stop-$index.log")
            val script = "echo '$marker'; echo ready; read -r command; [ \"\$command\" = stop ] || exit 8; $finish"
            ManagedProcess("fake-server", listOf("bash", "-c", script), root, log).use { server ->
                server.waitForLog(Regex("ready"), Duration.ofSeconds(3), "fake readiness")
                if (succeeds) stopAndSaveServer(server, log, Duration.ofSeconds(3))
                else assertThrows(IllegalStateException::class.java) { stopAndSaveServer(server, log, Duration.ofSeconds(3)) }
            }
        }
    }

    private fun testRepoRoot(value: String? = System.getProperty("bc.repo.root")): Path {
        require(!value.isNullOrBlank()) { "Run through Gradle or set -Dbc.repo.root=/path/to/good-content-modpack" }
        return Path.of(value).toAbsolutePath().normalize()
    }

    @Test fun directTestsExplainMissingCheckoutProperty() {
        for (value in listOf(null, "  ")) {
            val error = assertThrows(IllegalArgumentException::class.java) { testRepoRoot(value) }
            assertTrue(error.message.orEmpty().contains("-Dbc.repo.root="))
        }
    }

    @Test fun invalidPublicRequestsStopBeforeAcquiringTheRuntimeLock(@TempDir root: Path) {
        val repo = testRepoRoot()
        val badRequests = listOf(
            listOf("test.main.kts", "dev"), listOf("test.main.kts", "smoke", "--minutes", "1"),
            listOf("test.main.kts", "soak", "--minutes", "0"),
            listOf("test.main.kts", "overworld-tele-soak", "--minutes", "60"),
            listOf("test.main.kts", "overworld-tele-soak", "--diagnose-from", "old/run.json"),
            listOf("test.main.kts", "smoke", "--client", "one.zip"),
            listOf("test.main.kts", "dimension-fonts", "--diagnose-from", "old/run.json"),
            listOf("release.main.kts", "--skip-tests"), listOf("release.main.kts", "--soak-minutes", "10081"),
            listOf("release.main.kts", "--runtime-tiers", "soak"),
            listOf("release.main.kts", "--use-bundled-mods", "--skip-tests"),
        )
        badRequests.forEachIndexed { index, args ->
            val command = listOf(repo.resolve(args.first()).toString()) + args.drop(1)
            ManagedProcess("invalid-cli", command, repo, root.resolve("invalid-$index.log"),
                mapOf("BC_PACK_TEST_STATE_ROOT" to root.resolve("lock-state").toString())).use {
                assertEquals(2, it.waitForExit(Duration.ofSeconds(30)))
            }
        }
        assertFalse(Files.exists(root.resolve("lock-state")))
    }

    @Test fun materializerBoundaryChecks(@TempDir root: Path) {
        val repo = testRepoRoot()
        Commands.run(listOf("python3", "-m", "unittest", "discover", "-s", "src/test/python", "-p", "test_materialize_client.py", "-v"), repo, root.resolve("python.log"),
            mapOf("TMPDIR" to root.toString()), Duration.ofSeconds(30))
    }

    @Test fun worldAxiomSupervisorBoundaryChecks(@TempDir(cleanup = CleanupMode.ON_SUCCESS) root: Path) {
        val repo = testRepoRoot()
        // Separate local shell-transaction suite, not part of the materializer's
        // 30-second budget and not a change to any runtime acceptance deadline.
        // Real filesystem-wide sync calls can exhaust one batch while later cases
        // are still queued. Keep the three-minute watchdog and each fixture's own
        // timeout, and run every discovered case exactly once in smaller batches.
        val tests = repo.resolve("src/test/python")
        val inventory = root.resolve("supervisor-cases.txt")
        val discover = """
            import pathlib, sys, unittest
            def cases(suite):
                for item in suite:
                    if isinstance(item, unittest.TestSuite): yield from cases(item)
                    else: yield item.id()
            suite = unittest.defaultTestLoader.discover('.', pattern='test_world_axiom_supervisor.py')
            pathlib.Path(sys.argv[1]).write_text('\n'.join(cases(suite)))
        """.trimIndent()
        val env = mapOf("TMPDIR" to root.toString())
        Commands.run(listOf("python3", "-c", discover, inventory.toString()), tests,
            root.resolve("supervisor-discovery.log"), env, Duration.ofSeconds(30))
        val ids = java.nio.file.Files.readAllLines(inventory)
        check(ids.isNotEmpty() && ids.distinct().size == ids.size)
        // Flush once, then let queued I/O drain without generating more journal
        // commits. Bound all preparation and never retry a supervisor case.
        Commands.run(listOf("python3", "-c", "from test_world_axiom_supervisor import await_fixture_io; await_fixture_io()"),
            tests, root.resolve("supervisor-preflush.log"), env, Duration.ofMinutes(3))
        ids.chunked(4).forEachIndexed { index, batch ->
            val log = root.resolve("supervisor-python-$index.log")
            try {
                Commands.run(listOf("python3", "-m", "unittest", "-v") + batch, tests, log, env, Duration.ofMinutes(3))
            } catch (failure: Exception) {
                // Preserve the actual failed case in the Gradle XML as well as the raw batch log.
                if (Files.isRegularFile(log)) System.err.println(Files.readString(log).takeLast(8192))
                throw failure
            }
        }
    }
}
