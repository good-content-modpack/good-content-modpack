package com.goodcontent.tests.release

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import com.goodcontent.tests.Hashes
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.nio.file.Files
import java.nio.file.Path
import java.util.concurrent.AbstractExecutorService
import java.util.concurrent.CountDownLatch
import java.util.concurrent.Executors
import java.util.concurrent.RejectedExecutionException
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicBoolean

class ReleaseAdmissionAndWorkerUnitTest {
    @TempDir lateinit var root: Path
    private val hash = "a".repeat(64)
    private fun source(repo: String) = QualifiedFreshSource(repo, "fixture-commit", hash, hash, hash,
        FreshInputSnapshot(root.resolve("qualification.json").toString(), hash))
    private fun mod(repo: String) = ActiveMod(repo, repo, "$repo.jar", emptyList())

    @Test fun hudPropertyOnlyBindsExactQualifiedStagedDependencyForKnownConsumers() {
        val hud = "hud-notification-library-1.0.1.jar"
        val key = "gameplayNoticesRuntimeJar"
        val staged = root.resolve("qualified-staging")
        for (consumer in listOf("thirst-was-taken-water-collection-and-purification", "diet-nutrition-and-metabolism")) {
            val good = source(consumer).copy(providerSha256 = mapOf(hud to hash, "other.jar" to hash),
                gradleProperties = mapOf(key to "@staging/$hud"))
            assertEquals(listOf("-P$key=${staged.resolve(hud)}"), freshGradleProperties(good, staged))
            for (bad in listOf(good.copy(repository = "other-consumer"), good.copy(providerSha256 = emptyMap()),
                good.copy(gradleProperties = mapOf(key to "@staging/other.jar")),
                good.copy(gradleProperties = mapOf(key to root.resolve(hud).toString()),
                    externalInputs = listOf(FreshInputSnapshot(root.resolve(hud).toString(), hash))))) {
                assertThrows(IllegalArgumentException::class.java) { freshGradleProperties(bad, staged) }
            }
        }
    }

    @Test fun exactHistoricalSealCannotOverlayAPlannedWorldManagementArtifact() {
        val repo = "lineage-world-succession-and-inheritance"
        val wlm = mod(repo).copy(artifact = "$repo-0.1.0.jar")
        val others = (1..48).map { mod("source$it") }
        val legacy = "bc.fresh_dist_provenance.v3"
        val frozen = "48-fresh-sources-plus-accepted-build1-wlm"
        val sources = others.map { source(it.repository) }
        val mods = others + wlm
        val result = legacyVisualMemberHashes(legacy, frozen, sources, mods)
        assertEquals(49, result.size)
        assertNotEquals(hash, result[wlm.artifact])
        assertThrows(IllegalArgumentException::class.java) {
            legacyVisualMemberHashes("bc.fresh_dist_provenance.v4", "all-active-qualified-fresh-sources", sources + source(repo), mods)
        }
        assertThrows(IllegalArgumentException::class.java) { legacyVisualMemberHashes(legacy, frozen, sources.dropLast(1) + source(repo), mods) }
        assertThrows(IllegalArgumentException::class.java) {
            legacyVisualMemberHashes(legacy, frozen, sources, others.dropLast(1) + others.last().copy(artifact = wlm.artifact) + wlm)
        }
    }

    @Test fun displayNameOrReviewRoleCannotSubstituteForIndependentRecordedPrincipal() {
        val mapper = jacksonObjectMapper()
        val accepted = mapper.readTree("""{"kind":"agent","id":"agent:reviewer","name":"Reviewer"}""")
        assertEquals("agent:reviewer", requireIndependentVisualReviewer("agent:producer", accepted))
        assertNull(releaseProducerId(emptyMap()))
        assertEquals("human:pack-owner", releaseProducerId(mapOf("BC_RELEASE_PRODUCER_ID" to "human:pack-owner")))
        assertThrows(IllegalArgumentException::class.java) { requireIndependentVisualReviewer(null, accepted) }
        assertThrows(IllegalArgumentException::class.java) { requireIndependentVisualReviewer("agent:reviewer", accepted) }
        assertThrows(IllegalArgumentException::class.java) {
            requireIndependentVisualReviewer("agent:producer", mapper.readTree("""{"kind":"human","id":"agent:reviewer"}"""))
        }
    }

    @Test fun failedPartialSubmissionCancelsAndDrainsPreviouslyStartedWorkers() {
        val delegate = Executors.newSingleThreadExecutor()
        val executor = object : AbstractExecutorService() {
            var submissions = 0
            override fun execute(command: Runnable) {
                if (submissions++ > 0) throw RejectedExecutionException("fixture rejected second submission")
                delegate.execute(command)
            }
            override fun shutdown() = delegate.shutdown()
            override fun shutdownNow(): List<Runnable> = delegate.shutdownNow()
            override fun isShutdown() = delegate.isShutdown
            override fun isTerminated() = delegate.isTerminated
            override fun awaitTermination(time: Long, unit: TimeUnit) = delegate.awaitTermination(time, unit)
        }
        val started = CountDownLatch(1)
        val stopped = AtomicBoolean(false)
        val block = CountDownLatch(1)
        assertThrows(RejectedExecutionException::class.java) {
            withReleaseWorkers(executor) { wave ->
                wave.submit {
                    started.countDown()
                    try { block.await(10, TimeUnit.SECONDS) }
                    finally { stopped.set(true) }
                }
                assertTrue(started.await(5, TimeUnit.SECONDS))
                wave.submit { error("rejected work must not run") }
            }
        }
        assertTrue(stopped.get())
        assertTrue(executor.isTerminated)
    }

    @Test fun interruptedLoggedWaitStopsAndReapsTheGuardianBeforeReturning() {
        var destroyed = false
        var reaped = false
        val process = object : Process() {
            override fun getOutputStream() = ByteArrayOutputStream()
            override fun getInputStream() = ByteArrayInputStream(byteArrayOf())
            override fun getErrorStream() = ByteArrayInputStream(byteArrayOf())
            override fun waitFor(): Int = throw InterruptedException("fixture interrupted wait")
            override fun waitFor(timeout: Long, unit: TimeUnit): Boolean { assertTrue(destroyed); reaped = true; return true }
            override fun exitValue(): Int = if (reaped) 143 else throw IllegalThreadStateException()
            override fun destroy() { destroyed = true }
        }
        try {
            assertThrows(InterruptedException::class.java) { waitForLoggedWorkload(process) }
            assertTrue(destroyed && reaped)
            assertTrue(Thread.currentThread().isInterrupted)
        } finally { Thread.interrupted() }
    }

    @Test fun providerViewDoesNotExposePrivateWritesUntilWavePassesFullPreflight() {
        val staging = Files.createDirectory(root.resolve("providers"))
        val privateOutputs = Files.createDirectory(root.resolve("private"))
        val a = mod("a")
        val b = mod("b")
        Files.writeString(staging.resolve(a.artifact), "previous A")
        Files.writeString(staging.resolve(b.artifact), "previous B")
        val built = withReleaseWorkers(Executors.newFixedThreadPool(2)) { wave ->
            listOf(a,b).map { target -> wave.submit {
                val privateJar = Files.writeString(privateOutputs.resolve(target.artifact), "complete ${target.repository}")
                assertEquals("previous A", Files.readString(staging.resolve(a.artifact)))
                assertEquals("previous B", Files.readString(staging.resolve(b.artifact)))
                BuiltMod(target, "fixture", privateJar, Hashes.sha256(privateJar), "rebuilt")
            } }.map { it.get() }
        }
        assertThrows(IllegalArgumentException::class.java) {
            publishProviderWave(staging, privateOutputs, listOf(built[0], built[1].copy(sha256 = hash)))
        }
        assertEquals("previous A", Files.readString(staging.resolve(a.artifact)))
        assertEquals("previous B", Files.readString(staging.resolve(b.artifact)))
        val published = publishProviderWave(staging, privateOutputs, built)
        assertEquals(listOf("complete a", "complete b"), published.map { Files.readString(it.jar) })
        assertTrue(published.all { it.jar.parent == staging && Hashes.sha256(it.jar) == it.sha256 })
    }
}
