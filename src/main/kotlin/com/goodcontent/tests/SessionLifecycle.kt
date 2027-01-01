package com.goodcontent.tests

import java.time.Duration

internal val OVERWORLD_DWELL: Duration = Duration.ofMinutes(10)
internal val DIMENSION_SWEEP: Duration = Duration.ofMinutes(30)

enum class SessionTier(val selector: String) {
    SMOKE("smoke"), OVERWORLD_TELE_SOAK("overworld-tele-soak"), TELE_SOAK("tele-soak"), DIMENSION_FONTS("dimension-fonts"), EMI_PAGES("emi-pages"), INDUSTRIAL_HEAT("industrial-heat");

    val isTeleSoak: Boolean get() = this == OVERWORLD_TELE_SOAK || this == TELE_SOAK
}

data class SessionRequest(val tier: SessionTier, val minutes: Long = 0, val stressSeed: Long? = null) {
    init {
        require(minutes == 0L) { "runtime tiers have fixed durations; --minutes is unsupported" }
        require(stressSeed == null || tier != SessionTier.INDUSTRIAL_HEAT) { "Heat requires its fixed fixture seed" }
    }

    // Reproduce the Build 221 heartbeat failure terrain; never select a seed by pass rate.
    val worldSeed: Long = stressSeed ?: if (tier.isTeleSoak) 1202216959740577874L else 424242L

    fun diagnostic(replay: Boolean, validating: Boolean): Boolean {
        require(!replay || stressSeed == null) { "A terrain stress run must start from the beginning" }
        val diagnostic = replay || stressSeed != null
        require(!validating || !diagnostic) { "Diagnostics cannot qualify a PT candidate" }
        return diagnostic
    }

    val connectedDuration: Duration get() = when (tier) {
        SessionTier.OVERWORLD_TELE_SOAK -> OVERWORLD_DWELL
        SessionTier.TELE_SOAK -> DIMENSION_SWEEP
        else -> Duration.ZERO
    }
}

interface SessionDriver {
    fun startServer()
    /** Launch while the server loads; do not attempt login until publication is verified. */
    fun startClients(heatPhase: String?)
    fun awaitServerReady()
    fun awaitClientJoined()
    /** Must verify current server membership AND fresh receipt in the real client, not a stale log marker. */
    fun heartbeat()
    fun ensureConnected()
    fun disconnectClient()
    fun saveAndStopServer()
    fun validate()
}

interface SessionClock {
    fun nanos(): Long
    fun sleep(duration: Duration)
}

object MonotonicSessionClock : SessionClock {
    override fun nanos(): Long = System.nanoTime()
    override fun sleep(duration: Duration) = Thread.sleep(duration.toMillis())
}

/** Ordinary campaigns have one lifecycle; heat explicitly verifies a second boot of its saved fixture. */
internal fun runLifecycle(request: SessionRequest, driver: SessionDriver, clock: SessionClock = MonotonicSessionClock,
    replay: DiagnosticReplay? = null) {
    fun boot(heatPhase: String? = null) {
        driver.startServer()
        driver.startClients(heatPhase)
        driver.awaitServerReady()
        driver.awaitClientJoined()
        driver.heartbeat()
    }
    if (request.tier == SessionTier.INDUSTRIAL_HEAT) {
        val heat = driver as? HeatDriver ?: error("Heat requires the instrumented two-client driver")
        for (phase in listOf("qualify", "restore")) {
            if (phase == "restore") heat.reopenSavedHeatFixture()
            boot(phase)
            heat.testHeat(phase)
            driver.disconnectClient()
            driver.saveAndStopServer()
            driver.validate()
        }
        heat.requireHeatPassed()
        return
    }
    boot()
    when (request.tier) {
        SessionTier.INDUSTRIAL_HEAT -> error("heat lifecycle handled above")
        SessionTier.EMI_PAGES -> (driver as? EmiPagesDriver ?: error("EMI sweep requires a real client")).testEmiPages()
        SessionTier.DIMENSION_FONTS -> (driver as? DimensionFontDriver ?: error("Font suite requires a real-client Font driver")).testDimensionFonts()
        SessionTier.TELE_SOAK, SessionTier.OVERWORLD_TELE_SOAK -> runTeleSoak(
            driver as? TeleSoakDriver ?: error("Tele Soak requires an instrumented real-client driver"),
            clock, replay, overworldOnly = request.tier == SessionTier.OVERWORLD_TELE_SOAK,
            terrainStress = request.stressSeed != null)
        SessionTier.SMOKE -> driver.ensureConnected()
    }
    driver.disconnectClient()
    driver.saveAndStopServer()
    driver.validate()
}
