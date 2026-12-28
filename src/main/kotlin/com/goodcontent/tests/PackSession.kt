package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.nio.file.Files
import java.nio.file.Path
import java.time.Duration
import java.time.Instant
import java.time.ZoneOffset
import java.time.format.DateTimeFormatter
import java.util.Properties
import java.util.UUID
import kotlin.io.path.createDirectories
import kotlin.io.path.exists
import kotlin.io.path.readText
import kotlin.io.path.writeText

fun main(args: Array<String>) {
    require(args.size == 6) { "usage: PackSession ROOT smoke|overworld-tele-soak|tele-soak|dimension-fonts|emi-pages|industrial-heat MINUTES CLIENT_ZIP SERVER_ZIP DIAGNOSTIC_SOURCE_OR_EMPTY" }
    require(!System.getenv("BC_PACK_TEST_LOCK_TOKEN").isNullOrBlank()) { "invoke ./test.main.kts so the session mutex is held" }
    val root = Path.of(args[0]).toAbsolutePath().normalize()
    val tier = SessionTier.entries.singleOrNull { it.selector == args[1] } ?: error("unknown session tier ${args[1]}")
    val request = SessionRequest(tier, args[2].toLong())
    require(args[3].isBlank() == args[4].isBlank()) { "supply both artifact paths" }
    val pair = if (args[3].isBlank()) CandidateLocator.locate(root) else CandidateLocator.locate(Path.of(args[3]), Path.of(args[4]))
    require(args[5].isBlank() || tier in setOf(SessionTier.SMOKE, SessionTier.TELE_SOAK)) {
        "$tier must start from the beginning; diagnostic replay is unsupported"
    }
    val singleHop = System.getenv("GC_PT_REPRO_HOP") == "1"
    require(!singleHop || (tier == SessionTier.TELE_SOAK && args[5].isNotBlank())) {
        "Single-hop diagnostics require a failed Tele Soak receipt"
    }
    val replay = args[5].takeIf(String::isNotBlank)?.let {
        loadDiagnosticReplay(root, tier, Path.of(it)).copy(singleHop = singleHop).also { source ->
            require(!singleHop || source.failedHop != null) { "No recorded hop to reproduce" }
        }
    }
    val runId = System.getenv("BC_TEST_RUN_ID")?.takeIf(String::isNotBlank)
        ?: DateTimeFormatter.ofPattern("yyyyMMdd'T'HHmmss'Z'").withZone(ZoneOffset.UTC).format(Instant.now()) + "-" + ProcessHandle.current().pid()
    val started = Instant.now()
    val evidence = SessionEvidence(root, runId, tier.selector, pair, diagnostic = replay != null)
    replay?.let { evidence.event("diagnostic_replay_source", mapOf("source_run_id" to it.sourceRunId,
        "source_evidence" to it.sourceEvidence.toString(), "source_candidate_hashes" to it.sourceCandidates,
        "failed_hop" to it.failedHop?.let { hop -> mapOf("dimension" to hop.dimension, "circuit" to hop.circuit) },
        "acceptance_eligible" to false)) }
    val session = PackSession(evidence, request, replay)
    val driver: SessionDriver = session
    require(!tier.isTeleSoak || driver is TeleSoakDriver) {
        "Tele Soak requires actual instrumented server/client dimension and TPS probes; no world was created"
    }
    var failure: Throwable? = null
    try {
        session.prepare()
        runLifecycle(request, session, replay = replay)
    } catch (error: Throwable) {
        failure = error
        session.diagnostics()
    } finally {
        try { session.close() } catch (cleanup: Throwable) {
            if (failure == null) failure = cleanup else failure.addSuppressed(cleanup)
        }
        try { session.recordLogMessages() } catch (logging: Throwable) {
            if (failure == null) failure = logging else failure.addSuppressed(logging)
        }
        // Mutation is a failure even when another stage has already failed.
        try { pair.assertUnchanged() } catch (mutation: Throwable) {
            if (failure == null) failure = mutation else failure.addSuppressed(mutation)
        }
        evidence.finish(failure)
    }
    failure?.let { throw it }
    if (System.getenv("GC_PT_VALIDATE") == "1") {
        require(replay == null) { "Diagnostic replay cannot qualify a PT candidate" }
        val receipt = evidence.directory.resolve("run.json")
        when (tier.selector) {
            "smoke" -> com.goodcontent.tests.release.validateSmokeEvidence(receipt, runId, pair, started)
            "tele-soak" -> com.goodcontent.tests.release.validateTeleSoakReceipt(receipt, runId, pair, started)
            "overworld-tele-soak" -> com.goodcontent.tests.release.validateOverworldTeleSoakReceipt(receipt, runId, pair, started)
        }
    }
}

internal fun stopAndSaveServer(server: ManagedProcess, log: Path, timeout: Duration = Duration.ofMinutes(3)) {
    val offset = Files.size(log)
    // Normal Minecraft stop performs its own complete save. A redundant console flush
    // keeps the tick watchdog active while serializing every chunk a second time.
    server.send("stop")
    check(server.waitForExit(timeout) == 0) { "server did not exit cleanly" }
    check(readLogFrom(log, offset).text.contains("ThreadedAnvilChunkStorage: All dimensions are saved")) {
        "server exited without fresh complete-save acknowledgement"
    }
}

// Limit only the disposable client. The dedicated server keeps the candidate's generation settings.
internal fun sessionClientDhOptions(text: String): String = buildString {
    append(text)
    // The stock DH 3 config omits these tables until first launch. Limit the fixture before then.
    if (text.startsWith("_version = 6\n")) {
        if ("[common.multiThreading]" !in text) append("\n[common.multiThreading]\nnumberOfThreads = 1\n")
        if ("[common.worldGenerator]" !in text) append("\n[common.worldGenerator]\ngeneratorPlan = \"DISABLED\"\n")
    }
}
    .replace(Regex("(?m)^([ \\t]*)numberOfThreads = \\d+$"), "$1numberOfThreads = 1")
    .replace(Regex("(?m)^([ \\t]*)enableDistantGeneration = true$"), "$1enableDistantGeneration = false")
    .replace(Regex("(?m)^([ \\t]*)generatorPlan = \"(?:SURFACE_THEN_CHUNKS|SURFACE_ONLY|CHUNKS_ONLY)\"$"),
        "$1generatorPlan = \"DISABLED\"")

internal fun sessionClientOptions(text: String): String {
    // Minecraft 1.20.1 accepts client simulation distances only in [5, 33].
    // Four is valid for the dedicated server, but is rejected by the client codec.
    val settings = mapOf("renderDistance" to "4", "simulationDistance" to "5", "maxFps" to "30",
        "graphicsMode" to "0", "ao" to "false", "entityShadows" to "false")
    return text.lineSequence().joinToString("\n") { line ->
        settings[line.substringBefore(':')]?.let { "${line.substringBefore(':')}:$it" } ?: line
    }
}

internal class PackSession(private val evidence: SessionEvidence, private val request: SessionRequest,
    private val replay: DiagnosticReplay? = null) : TeleSoakDriver, DimensionFontDriver, EmiPagesDriver, HeatDriver, AutoCloseable {
    private val pair = evidence.pair
    private val root = evidence.root
    private val fixture = evidence.fixture
    private val java = (System.getenv("BC_JAVA")?.let(Path::of)
        ?: System.getenv("JAVA_HOME")?.let { Path.of(it, "bin/java") }
        ?: Path.of(System.getProperty("java.home"), "bin/java")).toAbsolutePath()
    private val username = "SmokeClient"
    private val heat = if (request.tier == SessionTier.INDUSTRIAL_HEAT) HeatSession(evidence) else null
    private var peer: ManagedProcess? = null
    private val serverLog = evidence.directory.resolve("server.log")
    private val forgeTpsSource by lazy { TeleSoakProbes.forgeTpsSource(serverLog.readText()) }
    private val clientLog = evidence.directory.resolve("client.log")
    private val clientRoot = fixture.resolve("client")
    private lateinit var serverRoot: Path
    private var supervisedWorldLaunch = false
    private var server: ManagedProcess? = null
    private var tickObserver: TickStallMonitor? = null
    private var client: ManagedProcess? = null
    private var display: ManagedProcess? = null
    private var joined = false
    private var disconnected = false
    private var stopped = false
    private var connection = ServerConnectionCursor(username)
    private inner class ServerConnectionCursor(player: String) {
        private var offset = 0L
        val witness = PlayerConnectionLog(player)
        fun poll() {
            val slice = readLogFrom(serverLog, offset)
            witness.append(slice.text)
            offset = slice.nextOffset
        }
    }
    private var connectedSince = -1L
    private var teleDimension: String? = null
    private var lastDimensionReceipt: Long? = null
    private var lastFontRefill = -1L
    private var dimensionProbeIndex = 0
    private var registeredTeleRoster: Set<String> = emptySet()
    private val port = freePort()
    private val displayNumber = freePort() - 6000
    private val displayAddress = "127.0.0.1:$displayNumber"
    private val authority = fixture.resolve("Xauthority")
    private val clientMain = System.getenv("BC_TEST_CLIENT_MAIN")?.let(Path::of)
        ?: Path.of(System.getProperty("user.home"), ".cache/bc/client-launcher")
    private val displayEnvironment = mapOf("DISPLAY" to displayAddress, "XAUTHORITY" to authority.toString(),
        "LIBGL_ALWAYS_SOFTWARE" to "1", "MESA_GL_VERSION_OVERRIDE" to "4.6", "MESA_GLSL_VERSION_OVERRIDE" to "460",
        "ALSOFT_DRIVERS" to "null")
    private val startupTimeout = Duration.ofMinutes(20)
    private val responseTimeout = Duration.ofSeconds(60)

    fun prepare() {
        check(System.getProperty("java.specification.version") == "17" && Files.isExecutable(java)) { "Java 17 is required" }
        val extracted = fixture.resolve("server")
        ZipContracts.extract(pair.server, extracted)
        serverRoot = extracted.resolve(ZipContracts.soleTopLevelDirectory(pair.server))
        require(!serverRoot.resolve("world").exists()) { "server ZIP contains a world; sessions require a fresh disposable world" }
        require(Files.isRegularFile(serverRoot.resolve("run.sh"))) { "server ZIP lacks its launcher" }
        val supervisor = serverRoot.resolve("lineage-world-succession-and-inheritance-server.sh")
        supervisedWorldLaunch = Files.isRegularFile(supervisor)
        (listOf("run.sh", "run-forge.sh") + if (supervisedWorldLaunch) listOf(supervisor.fileName.toString()) else emptyList()).forEach {
            check(serverRoot.resolve(it).toFile().setExecutable(true)) { "cannot enable server launcher $it" }
        }
        serverRoot.resolve("eula.txt").writeText("eula=true\n")
        val props = serverRoot.resolve("server.properties")
        val values = Properties().apply { Files.newInputStream(props).use(::load) }
        values.setProperty("online-mode", "false")
        values.setProperty("server-ip", "127.0.0.1")
        values.setProperty("server-port", port.toString())
        values.setProperty("max-tick-time", "30000") // Disposable extracted copy only.
        values.setProperty("level-name", "world")
        // Fresh remote chunks in modded Overworld can generate faster than a
        // 9x9 server view can finish; a 5x5 view still loads fresh terrain on
        // every move without pre-generating it or relaxing the TPS threshold.
        val distance = if (request.tier.isTeleSoak) "2" else "4"
        values.setProperty("view-distance", distance)
        values.setProperty("simulation-distance", distance)
        if (heat != null) values.setProperty("level-seed", "424242")
        Files.newOutputStream(props).use { values.store(it, "Disposable session profile; packaged inputs remain unchanged") }
        val serverHeap = if (request.tier.isTeleSoak) "-Xms4G\n-Xmx10G\n"
            else "-Xms1G\n-Xmx6G\n"
        serverRoot.resolve("user_jvm_args.txt").writeText(serverHeap + "-XX:+UseG1GC\n-Dfile.encoding=UTF-8\n-Dgc.fixture.monitorTicks=true\n" +
            when {
                request.tier.isTeleSoak -> "-Dbc.pack_test.debug=true\n-Xlog:gc*:file=tele-soak-gc.log:time,uptime,level,tags:filecount=3,filesize=10m\n"
                request.tier == SessionTier.DIMENSION_FONTS -> "-Dbc.pack_test.debug=true\n"
                heat != null -> "-Dbc.heat.fixture=true\n"
                else -> ""
            })
        val backups = serverRoot.resolve("config/ftbbackups2.json")
        if (Files.isRegularFile(backups)) backups.writeText(backups.readText().replace("\"enabled\": true", "\"enabled\": false"))
        Commands.run(listOf("python3", root.resolve("src/main/resources/materialize_client.py").toString(), pair.client.toString(), clientRoot.toString()),
            fixture, evidence.directory.resolve("client-materialization.log"))
        if (request.tier == SessionTier.EMI_PAGES) {
            val scripts = clientRoot.resolve("kubejs/startup_scripts").createDirectories()
            val probe = Files.copy(root.resolve("src/main/resources/emi_page_sweep.js"), scripts.resolve("emi_page_sweep.js"))
            evidence.event("emi_probe_installed", mapOf("sha256" to Hashes.sha256(probe)))
        }
        configureClientProfile()
        heat?.install(serverRoot,clientRoot)
        Commands.run(listOf("xauth", "-f", authority.toString(), "add", displayAddress, "MIT-MAGIC-COOKIE-1", UUID.randomUUID().toString().replace("-", "")),
            fixture, evidence.directory.resolve("xauth.log"))
        evidence.event("prepared", mapOf("fresh_world" to true, "restored_epoch" to false, "server_port" to port,
            "visual_profile" to null, "sandbox_sha256" to null,
            "profile" to if (request.tier == SessionTier.DIMENSION_FONTS) "disposable real-client Font round trips; charged fixture origins, native interactions, server distance 4"
                else if (request.tier == SessionTier.EMI_PAGES) "real client; fixture-only EMI index scroll observer"
                else if (heat != null) "instrumented heat chains; two loopback clients, chunk reload and saved-world restart"
                else "loopback offline authentication, server distances 4 (both Tele Soaks 2), client render 4/simulation 5, software-rendered client; Tele Soak server heap 4-10 GiB and all client heaps 2-8 GiB; no feature scenarios",
            "requested_connected_seconds" to request.connectedDuration.seconds,
            "diagnostic_remaining_seconds" to replay?.remainingSeconds(request)))
    }

    private fun configureClientProfile() {
        val options = clientRoot.resolve("options.txt")
        if (Files.isRegularFile(options)) {
            options.writeText(sessionClientOptions(options.readText()))
        }
        val dh = clientRoot.resolve("config/DistantHorizons.toml")
        if (Files.isRegularFile(dh)) dh.writeText(sessionClientDhOptions(dh.readText()))
    }

    override fun startServer() {
        check(server == null) { "server may only start once" }
        server = ManagedProcess("server", listOf("./run.sh", "nogui"), serverRoot, serverLog,
            mapOf("BC_JAVA" to java.toString()))
        tickObserver = TickStallMonitor(server!!.pid, serverRoot.resolve("gc-fixture-ticks.bin"),
            evidence.directory.resolve("tick-stalls"), java.resolveSibling("jcmd"))
        evidence.event("server_started", launchIdentity(server!!))
    }

    override fun awaitServerReady() {
        // A supervised world first boots a closed candidate; only its final launch is playable.
        // The current pack has no supervisor and starts Forge directly from run.sh.
        val ready = Regex("Done \\([0-9.]+s\\)!.*For help")
        server!!.waitUntil(startupTimeout, "published world server readiness") {
            val output = serverLog.readText()
            check(!output.contains("Failed to start the minecraft server")) {
                "server failed during startup; see $serverLog"
            }
            if (supervisedWorldLaunch) {
                val finalLaunch = output.lastIndexOf("launching current world under lifecycle supervision")
                finalLaunch >= 0 && ready.containsMatchIn(output.substring(finalLaunch))
            } else ready.containsMatchIn(output)
        }
        evidence.event("server_ready")
    }

    override fun connectClient() {
        check(client == null) { "client may only connect once; reconnect is not a recovery strategy" }
        // TCP + an explicit cookie avoids X11 sockets/lock files in /tmp.
        val resolution = "1280x720"
        display = ManagedProcess("display", listOf("Xvfb", ":$displayNumber", "-screen", "0", "${resolution}x24",
            "-nolisten", "unix", "-listen", "tcp", "-nolock", "-noreset", "-auth", authority.toString()), fixture,
            evidence.directory.resolve("display.log"))
        Thread.sleep(1000)
        check(display!!.alive) { "Xvfb failed; see display.log" }
        // Warm Mesa on this display before Forge starts its short game-window timer.
        // On a cold launcher cache PortableMC still has to download GLFW first.
        if (Files.isRegularFile(clientMain.resolve("libraries/org/lwjgl/lwjgl-glfw/3.3.1/lwjgl-glfw-3.3.1-natives-linux.jar"))) {
            Commands.run(listOf("python3", root.resolve("scripts/lineage_checks/display.py").toString(), clientMain.toString()),
                fixture, evidence.directory.resolve("display-preflight.log"), displayEnvironment, Duration.ofSeconds(90))
        }
        client = launchClient(clientRoot, username, clientLog, resolution)
        evidence.event("client_started", launchIdentity(client!!) + mapOf("username" to username))
    }

    private fun launchClient(clientRoot: Path, username: String, clientLog: Path, resolution: String): ManagedProcess {
        val manifest = jacksonObjectMapper().readTree(fixture.resolve("client-manifest.json").toFile())
        val mc = manifest.path("minecraft").path("version").asText()
        val loader = manifest.path("minecraft").path("modLoaders").single { it.path("primary").asBoolean() }.path("id").asText()
        require(mc == "1.20.1" && loader.startsWith("forge-")) { "unsupported client manifest loader: $mc/$loader" }
        val offlineId = UUID.nameUUIDFromBytes("OfflinePlayer:$username".toByteArray()).toString().replace("-", "")
        // The full client's initial resource reload nearly exhausted the former 4 GiB Smoke heap
        // and stalled the first login until Minecraft's 30-second network read timeout fired.
        // Use the existing Tele Soak heap for every tier; no continuity or TPS gate changes.
        val jvm = "-Xms2G -Xmx8G -XX:+UseG1GC -Dfile.encoding=UTF-8 -Djava.net.preferIPv6Addresses=false" +
            (if (heat != null) " -Dbc.heat.fixture=true" else "")
        val launcher = listOf("pipx", "run", "--spec", "portablemc==4.4.1", "portablemc")
        return ManagedProcess(if (username == "HeatPeer") "heat-peer" else "client", launcher + listOf(
            "--main-dir", clientMain.toString(), "--work-dir", clientRoot.toString(), "--timeout", "120", "start", "--jvm", java.toString(),
            "--jvm-args=$jvm", "--resolution", resolution, "-u", username, "-i", offlineId,
            "-s", "127.0.0.1", "-p", port.toString(), "forge:$mc-${loader.removePrefix("forge-")}"), clientRoot, clientLog,
            displayEnvironment)
    }

    override fun awaitClientJoined() {
        server!!.waitUntil(startupTimeout, "real client join") {
            check(client!!.alive) { "client exited before joining; see $clientLog" }
            connection.poll()
            connection.witness.online
        }
        joined = true
        evidence.event("client_joined")
        if (request.tier == SessionTier.SMOKE) {
            // A chat receipt alone can arrive before the first DH render pass.
            val gameLog = clientRoot.resolve("logs/latest.log")
            var receipt: String? = null
            client!!.waitUntil(Duration.ofMinutes(3), "Distant Horizons in-world renderer setup; see $gameLog") {
                ensureConnected()
                receipt = if (!Files.isRegularFile(gameLog)) null else Files.lines(gameLog).use { lines ->
                    lines.filter { it.contains("[Render thread/INFO]") && it.endsWith(": Renderer setup complete") }
                        .findFirst().orElse(null)
                }
                receipt != null
            }
            evidence.event("dh_renderer_ready", mapOf("line" to receipt))
        }
    }

    override fun ensureConnected() {
        check(joined && !disconnected && server!!.alive && client!!.alive && display!!.alive) { "session process exited or client is not connected" }
        connection.poll()
        check(connection.witness.online) { "client is not inside the required connected interval" }
    }

    override fun heartbeat() = heartbeatFor(teleDimension)

    override fun heartbeatDuringArrival(deadline: ProbeDeadline) = heartbeatFor(null, deadline)

    override fun heartbeatInDimension(dimension: String, deadline: ProbeDeadline?) {
        check(teleDimension == dimension) { "cannot refresh the wrong dimension receipt: $dimension" }
        heartbeatFor(dimension, deadline)
    }

    private fun bounded(timeout: Duration, parent: ProbeDeadline? = null): ProbeDeadline =
        ProbeDeadline(System::nanoTime, System.nanoTime() + timeout.toNanos()).earlier(parent)

    private fun dimensionReceiptDeadline(dimension: String): ProbeDeadline {
        val previous = checkNotNull(lastDimensionReceipt) { "no prior dimension receipt for $dimension" }
        return ProbeDeadline(System::nanoTime, previous + Duration.ofSeconds(30).toNanos())
    }

    private fun heartbeatFor(dimension: String?, deadline: ProbeDeadline? = null) {
        ensureConnected()
        val duration = if (connectedSince < 0) startupTimeout else responseTimeout
        val freshness = if (dimension != null && dimension == teleDimension) dimensionReceiptDeadline(dimension) else null
        val budget = bounded(duration, deadline).earlier(freshness)
        budget.requireOpen("fresh client receipt for ${dimension ?: "arrival"}")
        val marker = "BC_SESSION_${UUID.randomUUID().toString().replace("-", "") }"
        val offset = if (Files.isRegularFile(clientLog)) Files.size(clientLog) else 0L
        val command = if (dimension == null) "execute as $username run tellraw @s {\"text\":\"$marker\"}"
            else "execute as $username at @s if dimension $dimension run tellraw @s {\"text\":\"$marker\"}"
        server!!.send(command)
        client!!.waitUntil(budget.requireOpen("fresh client heartbeat"), "fresh client heartbeat $marker") {
            ensureConnected()
            readLogFrom(clientLog, offset).text.contains(marker)
        }
        val receivedAt = System.nanoTime()
        budget.requireOpenAt(receivedAt, "fresh client heartbeat receipt")
        if (connectedSince < 0) {
            connectedSince = receivedAt
            evidence.event("connected_interval_started", mapOf("required_seconds" to request.connectedDuration.seconds))
        }
        if (dimension != null) lastDimensionReceipt = receivedAt
        evidence.event("heartbeat", mapOf("marker" to marker, "server_alive" to true, "client_received" to true,
            "verified_dimension" to dimension,
            "server_process_tree_rss_bytes" to processTreeMemory(server!!), "client_process_tree_rss_bytes" to processTreeMemory(client!!)))
    }

    override fun testHeat(phase: String) {
        val suite = requireNotNull(heat)
        val host = requireNotNull(server)
        val second = launchClient(suite.peerRoot, "HeatPeer", suite.peerLog, "1280x720")
        peer = second
        evidence.event("heat_peer_started", launchIdentity(second) + mapOf("phase" to phase))
        val peerConnection = ServerConnectionCursor("HeatPeer")
        fun pollPeer() {
            ensureConnected()
            check(second.alive) { "HeatPeer exited" }
            peerConnection.poll()
        }
        fun connected() {
            pollPeer()
            check(peerConnection.witness.online) { "HeatPeer is not inside the required connected interval" }
        }
        host.waitUntil(startupTimeout, "HeatPeer join") { pollPeer(); peerConnection.witness.online }
        val marker = "BC_HEAT_${UUID.randomUUID()}"
        val from = Files.size(suite.peerLog)
        host.send("execute as HeatPeer run tellraw @s {\"text\":\"$marker\"}")
        second.waitUntil(startupTimeout, "HeatPeer heartbeat") { connected(); readLogFrom(suite.peerLog, from).text.contains(marker) }
        heartbeat()
        suite.observe(phase,host,serverRoot,clientRoot,::connected)
        heartbeat()
        connected()
        kickAndVerify(host, "HeatPeer", "Heat phase complete", peerConnection, ::ensureConnected)
        second.close()
        peerConnection.poll()
        peer = null
    }

    override fun reopenSavedHeatFixture() {
        val suite = requireNotNull(heat)
        check(stopped && disconnected && peer == null && server?.alive == false)
        suite.requireRestartFixture()
        server!!.close()
        tickObserver?.close()
        tickObserver = null
        for (log in listOf(serverLog, clientLog, suite.peerLog, evidence.directory.resolve("display.log"))) {
            Files.move(log, qualificationLog(log))
        }
        server = null; client = null; display = null
        disconnected = false; stopped = false; joined = false; connectedSince = -1L
        connection = ServerConnectionCursor(username)
        evidence.event("heat_saved_world_reopened", mapOf("level_sha256" to Hashes.sha256(serverRoot.resolve("world/level.dat"))))
    }

    override fun requireHeatPassed() = requireNotNull(heat).requirePassed()

    override fun testEmiPages() {
        awaitEmiPageSweep(clientRoot.resolve("logs/latest.log"), client!!, evidence, ::ensureConnected)
        heartbeat()
    }

    override fun testDimensionFonts() {
        val overworld = "minecraft:overworld"
        fun probe(command: String, pattern: Regex): MatchResult {
            ensureConnected()
            val offset = Files.size(serverLog)
            server!!.send(command)
            var receipt: MatchResult? = null
            server!!.waitUntil(responseTimeout, "$command: $pattern") {
                ensureConnected()
                val fresh = readLogFrom(serverLog, offset).text
                check("BC_FONT_HARNESS_ENTER_FAILED" !in fresh) { "Font entry failed: $command; see $serverLog" }
                receipt = pattern.find(fresh)
                receipt != null
            }
            return requireNotNull(receipt)
        }
        val weights = probe("font audit", Regex("Font candidate weights: ([^\\r\\n]+)\\r?\\n")).groupValues[1]
        DimensionFonts.requireAudit(weights)
        evidence.event("font_roster", mapOf("audit" to weights, "destinations" to DimensionFonts.destinations))
        heartbeatFor(overworld)
        // This fresh-world travel fixture must not depend on finding a sturdy
        // natural surface two blocks diagonally from a random spawn. Keep every
        // existing block; stage the player once, before any measured round trip.
        val spawn = readPlayerLanding()
        val sx = kotlin.math.floor(spawn.x).toInt()
        val sz = kotlin.math.floor(spawn.z).toInt()
        server!!.send("fill ${sx-2} 300 ${sz-2} ${sx+10} 300 ${sz+10} minecraft:bedrock keep")
        val ready = "BC_FONT_PAD_${UUID.randomUUID()}"
        probe("execute as $username if block $sx 300 $sz minecraft:bedrock if block $sx 301 $sz minecraft:air " +
            "if block $sx 302 $sz minecraft:air run say $ready", Regex("\\[$username] $ready"))
        server!!.send("tp $username ${sx + 0.5} 301 ${sz + 0.5}")
        heartbeatFor(overworld)
        check(readPlayerLanding().y == 301.0) { "Font fixture pad landing failed" }
        evidence.event("font_fixture_pad", mapOf("x" to sx, "y" to 300, "z" to sz))
        for ((font, destination) in DimensionFonts.destinations) {
            evidence.event("font_case_started", mapOf("font" to font, "destination" to destination))
            val asPlayer = "execute as $username at @s run font"
            val entry = probe("$asPlayer harness_enter $font", Regex(
                "BC_FONT_HARNESS_ENTER player=$username template=$font origin=BlockPos\\{x=(-?\\d+), y=(-?\\d+), z=(-?\\d+)\\}"))
            val (x, y, z) = entry.destructured
            heartbeatFor(destination)
            probe("$asPlayer harness_return", Regex(
                "BC_FONT_HARNESS_RETURN player=$username template=$font seal=[^\\r\\n]+ destination=minecraft:overworld\\s"))
            heartbeatFor(overworld)
            val landing = readPlayerLanding()
            check(kotlin.math.abs(landing.x - (x.toInt() + 0.5)) <= 1 &&
                kotlin.math.abs(landing.y - (y.toInt() + 1)) <= 1 &&
                kotlin.math.abs(landing.z - (z.toInt() + 0.5)) <= 1) {
                "$font returned to $landing instead of its origin at $x,$y,$z"
            }
            probe("font list_runs", Regex("No active or pending font runs\\."))
            evidence.event("font_round_trip_passed", mapOf("font" to font, "destination" to destination,
                "origin" to listOf(x.toInt(), y.toInt(), z.toInt()), "returned" to listOf(landing.x, landing.y, landing.z)))
        }
    }

    override fun registeredDimensions(progress: () -> Unit): List<String> {
        progress()
        ensureConnected()
        if (dimensionProbeIndex > 0) {
            // A second full runtimedata dump scans the entire accumulated recipe
            // graph and can stall this long-lived server long enough to drop the
            // client. Probe each initially discovered live level on the server
            // instead; a registered level cannot be added during this session.
            val ids = registeredTeleRoster.sorted()
            ids.forEach { dimension ->
                val marker = "BC_DIM_${UUID.randomUUID().toString().replace("-", "") }"
                val offset = Files.size(serverLog)
                server!!.send("execute in $dimension run say $marker")
                server!!.waitUntil(responseTimeout, "live server level $dimension") {
                    progress()
                    ensureConnected()
                    readLogFrom(serverLog, offset).text.contains(marker)
                }
            }
            dimensionProbeIndex++
            evidence.event("live_dimension_probe", mapOf("dimensions" to ids,
                "method" to "fresh_execute_in_per_level", "levels_verified" to ids.size))
            return ids
        }
        val output = serverRoot.resolve("generated/runtime-dumps")
        val completion = output.resolve("snapshot.json")
        val previous = if (Files.isRegularFile(completion))
            jacksonObjectMapper().readTree(completion.toFile()).path("snapshot_id").asText() else ""
        // The fresh source-built diagnostics provider enumerates MinecraftServer.levelKeys(),
        // including progression-gated dimensions. No hand-maintained destination whitelist.
        server!!.send("runtimedata dump")
        server!!.waitUntil(Duration.ofMinutes(3), "fresh live dimension registry snapshot") {
            progress()
            ensureConnected()
            Files.isRegularFile(completion) && runCatching {
                jacksonObjectMapper().readTree(completion.toFile()).path("snapshot_id").asText() != previous &&
                    TeleSoakProbes.dimensions(output).isNotEmpty()
            }.getOrDefault(false)
        }
        val index = dimensionProbeIndex++
        val copy = evidence.directory.resolve("dimension-registry-$index")
        copy.createDirectories()
        Files.copy(completion, copy.resolve("snapshot.json"))
        Files.copy(output.resolve("dimensions.json"), copy.resolve("dimensions.json"))
        val ids = TeleSoakProbes.dimensions(copy)
        if (dimensionProbeIndex == 1) registeredTeleRoster = ids.toSet()
        evidence.event("live_dimension_probe", mapOf("dimensions" to ids, "snapshot" to copy.toString(),
            "snapshot_sha256" to Hashes.sha256(copy.resolve("snapshot.json")),
            "dimensions_sha256" to Hashes.sha256(copy.resolve("dimensions.json"))))
        return ids
    }

    private val preparedLandings = mutableSetOf<String>()
    private data class Landing(val x: Double, val y: Double, val z: Double) {
        val chunk: Pair<Int, Int> get() = kotlin.math.floor(x / 16).toInt() to kotlin.math.floor(z / 16).toInt()
    }
    private val lastLanding = mutableMapOf<String, Landing>()
    private val visitedChunks = mutableMapOf<String, MutableSet<Pair<Int, Int>>>()
    private val remoteCursor = RemoteLandingCursor()
    private var requestedLanding: Landing? = null

    override fun prepareLanding(dimension: String, progress: () -> Unit) {
        ensureConnected()
        require(dimension in registeredTeleRoster) { "destination not in live dimension roster: $dimension" }
        if (preparedLandings.isEmpty()) {
            server!!.send("gamemode spectator $username")
            val marker = "BC_SPECTATOR_${UUID.randomUUID().toString().replace("-", "") }"
            val offset = Files.size(serverLog)
            server!!.send("execute as $username if entity @s[gamemode=spectator] run say $marker")
            server!!.waitUntil(responseTimeout, "safe spectator mode for remote ungenerated chunk hops") {
                ensureConnected()
                readLogFrom(serverLog, offset).text.contains(marker)
            }
            evidence.event("remote_hop_profile", mapOf("gamemode" to "spectator", "terrain_pre_generated" to false,
                "target_spacing_blocks" to 10000))
        }
        // Spectators safely land in genuinely fresh terrain; no force-load/fill
        // is permitted here because it would pre-generate the stress target.
        progress()
        check(preparedLandings.add(dimension)) { "duplicate dimension preparation for $dimension" }
        evidence.event("remote_destination_eligible", mapOf("dimension" to dimension,
            "terrain_pre_generated" to false, "safe_mode" to "spectator"))
    }

    override fun teleportTo(dimension: String, deadline: ProbeDeadline) {
        ensureConnected()
        deadline.requireOpen("fresh hop to $dimension")
        require(dimension in preparedLandings) { "destination was not verified in the live dimension roster: $dimension" }
        // Bumblezone is Font-only. Unbind its test Font before leaving, without
        // returning to the already visited origin chunk. Never weaken the entry gate.
        if (teleDimension == "the_bumblezone:the_bumblezone" && dimension != teleDimension) {
            val offset = Files.size(serverLog)
            server!!.send("execute as $username run font harness_abandon")
            val budget = bounded(responseTimeout, deadline)
            server!!.waitUntil(budget.requireOpen("Font abandonment"), "Font abandonment before fresh hop to $dimension") {
                ensureConnected()
                readLogFrom(serverLog, offset).text.contains("BC_FONT_HARNESS_ABANDON player=$username ")
            }
            budget.requireOpen("Font abandonment")
            evidence.event("font_abandoned", mapOf("before_dimension" to dimension, "return_teleport" to false))
        }
        val previousDimension = teleDimension
        val previous = lastLanding[dimension]
        // Per-dimension counters can reuse a Font destination reached earlier
        // from another dimension. Advance the test itinerary globally instead.
        requestedLanding = if (dimension == "the_bumblezone:the_bumblezone" && previousDimension != dimension) null
            else Landing(remoteCursor.nextX(), 91.0, previous?.z ?: 0.5)
        requestedLanding?.let { landing ->
            check(landing.chunk !in visitedChunks[dimension].orEmpty()) { "reused remote chunk in $dimension: ${landing.chunk}" }
        }
        deadline.requireOpen("fresh hop to $dimension")
        teleDimension = dimension
        lastDimensionReceipt = null
        // Charge belongs to the active Font, not to each 10,000-block relocation.
        // Resetting this clock on every jump starves the one-minute refill forever.
        if (requestedLanding == null) {
            lastFontRefill = System.nanoTime()
            // The remote Deep Void column can end in non-sturdy terrain. Provide
            // a floor only in already loaded air in this disposable fixture. The
            // Font still validates clearance and is the only way into Bumblezone.
            server!!.send("execute at $username if loaded ~2 300 ~2 run setblock ~2 300 ~2 minecraft:bedrock keep")
            server!!.send("execute as $username run font harness_enter bumblezone")
            evidence.event("font_entry_requested", mapOf("dimension" to dimension, "path" to "test-gated real Font interaction"))
        } else {
            val target = requestedLanding!!
            if (dimension == "the_deep_void:endless_abyss" && previousDimension != dimension) {
                // Deep Void 1.99.6 forces every dimension entry to (10, 5, 0).
                // Enter there first, without touching the fresh test chunk. Only
                // move on from the native spawn; verifyArrival still proves the
                // remote position, dimension and client receipt on every visit.
                // Decimal coordinates prevent command parsing from adding a half-block offset.
                server!!.send("execute in $dimension run tp $username 10.0 5.0 0.0")
                server!!.send("execute as $username at @s if dimension $dimension positioned 10.0 5.0 0.0 " +
                    "if entity @s[distance=..0.01] run tp @s ${target.x} ${target.y} ${target.z}")
                evidence.event("abyss_entry_requested", mapOf("dimension" to dimension, "remote_x" to target.x))
            } else {
                server!!.send("execute in $dimension run tp $username ${target.x} ${target.y} ${target.z}")
            }
        }
    }

    override fun verifyArrival(dimension: String, deadline: ProbeDeadline, progress: (ProbeDeadline) -> Unit) {
        require(dimension == teleDimension) { "arrival dimension changed unexpectedly" }
        val budget = bounded(responseTimeout, deadline)
        val actual = readPlayerLanding(budget) { progress(budget) }
        evidence.event("arrival_position_observed", mapOf("dimension" to dimension,
            "x" to actual.x, "y" to actual.y, "z" to actual.z,
            "requested_x" to requestedLanding?.x, "requested_y" to requestedLanding?.y,
            "requested_z" to requestedLanding?.z))
        val marker = "BC_ARRIVAL_${UUID.randomUUID().toString().replace("-", "") }"
        val offset = Files.size(clientLog)
        val positionClause = requestedLanding?.let { target ->
            " positioned ${target.x} ${target.y} ${target.z} if entity @s[distance=..1]"
        } ?: ""
        budget.requireOpen("arrival in $dimension")
        server!!.send("execute as $username at @s if dimension $dimension$positionClause run tellraw @s {\"text\":\"$marker\"}")
        client!!.waitUntil(budget.requireOpen("arrival in $dimension"), "server dimension and current client arrival in $dimension") {
            ensureConnected()
            progress(budget)
            readLogFrom(clientLog, offset).text.contains(marker)
        }
        val arrivalReceiptAt = System.nanoTime()
        budget.requireOpenAt(arrivalReceiptAt, "qualified arrival in $dimension")
        requestedLanding?.let { target ->
            check(kotlin.math.abs(actual.x - target.x) <= 1 && kotlin.math.abs(actual.y - target.y) <= 1 &&
                kotlin.math.abs(actual.z - target.z) <= 1) {
                "server/player position differs from the fresh requested chunk in $dimension: $actual vs $target"
            }
        }
        val previous = lastLanding[dimension]
        val distance = previous?.let { kotlin.math.hypot(actual.x - it.x, actual.z - it.z) }
        check(distance == null || distance >= 9999.0) {
            "hop moved less than 10,000 blocks in $dimension: $distance"
        }
        check(visitedChunks.getOrPut(dimension, ::mutableSetOf).add(actual.chunk)) {
            "teleported into a previously visited chunk in $dimension: ${actual.chunk}"
        }
        remoteCursor.observe(actual.x)
        lastLanding[dimension] = actual
        lastDimensionReceipt = arrivalReceiptAt
        evidence.event("landing_verified", mapOf("dimension" to dimension, "x" to actual.x, "y" to actual.y,
            "z" to actual.z, "chunk_x" to actual.chunk.first, "chunk_z" to actual.chunk.second,
            "distance_from_previous" to distance, "novel_chunk" to true,
            "route" to if (requestedLanding == null) "native_font" else "remote_ungenerated_chunk"))
        evidence.event("client_dimension_receipt", mapOf("dimension" to dimension, "marker" to marker,
            "server_conditional" to true, "server_position_conditional" to (requestedLanding != null),
            "fresh_client_log_offset" to offset))
    }

    private fun readPlayerLanding(budget: ProbeDeadline = bounded(responseTimeout), progress: () -> Unit = {}): Landing {
        budget.requireOpen("fresh server-side player position")
        val offset = Files.size(serverLog)
        server!!.send("data get entity $username Pos")
        val pattern = Regex("has the following entity data: \\[([-+0-9.eE]+)d, ([-+0-9.eE]+)d, ([-+0-9.eE]+)d]")
        var observation: MatchResult? = null
        server!!.waitUntil(budget.requireOpen("fresh server-side player position"), "fresh server-side player position") {
            ensureConnected()
            progress()
            observation = pattern.find(readLogFrom(serverLog, offset).text)
            observation != null
        }
        budget.requireOpen("fresh server-side player position")
        val match = requireNotNull(observation)
        return Landing(match.groupValues[1].toDouble(), match.groupValues[2].toDouble(), match.groupValues[3].toDouble())
    }

    override fun ensureInDimension(dimension: String, deadline: ProbeDeadline?) {
        ensureConnected()
        check(teleDimension == dimension) { "expected current dimension $dimension" }
        val freshness = dimensionReceiptDeadline(dimension)
        freshness.requireOpen("30-second server-conditional client receipt for $dimension")
        if (dimension == "the_bumblezone:the_bumblezone" &&
            System.nanoTime() - lastFontRefill >= Duration.ofSeconds(60).toNanos()) {
            val budget = bounded(responseTimeout, deadline).earlier(freshness)
            budget.requireOpen("active Font charge replenishment in $dimension")
            val offset = Files.size(serverLog)
            server!!.send("execute as $username run font harness_refill")
            server!!.waitUntil(budget.requireOpen("active Font charge replenishment"), "active Font charge replenishment in $dimension") {
                ensureConnected()
                readLogFrom(serverLog, offset).text.contains("BC_FONT_HARNESS_REFILL player=$username ")
            }
            budget.requireOpen("active Font charge replenishment in $dimension")
            lastFontRefill = System.nanoTime()
            evidence.event("font_refilled", mapOf("dimension" to dimension, "fixture_only" to true))
        }
    }

    override fun currentTps(deadline: ProbeDeadline): Double {
        ensureConnected()
        val budget = bounded(Duration.ofSeconds(30), deadline)
        budget.requireOpen("fresh Forge TPS sample")
        val offset = Files.size(serverLog)
        server!!.send("forge tps")
        // A delayed console reply must not leave the independent 30-second
        // client-proof window empty. Request a real, dimension-qualified client
        // marker while waiting, without treating it as a TPS sample or extending
        // the existing 30-second console and 120-second hop deadlines.
        val started = System.nanoTime()
        var checkedClientDuringWait = false
        var sample: Double? = null
        server!!.waitUntil(budget.requireOpen("fresh Forge TPS sample"), "fresh Forge overall TPS sample") {
            ensureConnected()
            val complete = readLogFrom(serverLog, offset).text.substringBeforeLast('\n', "")
            sample = TeleSoakProbes.overallTpsOrNull(complete)
            if (sample == null && !checkedClientDuringWait &&
                System.nanoTime() - started >= Duration.ofSeconds(8).toNanos()) {
                checkedClientDuringWait = true
                heartbeatFor(teleDimension, budget) // Actual server-conditional tellraw received in the live client.
                budget.requireOpen("fresh Forge TPS sample during client proof")
            }
            sample != null
        }
        budget.requireOpen("fresh Forge TPS receipt")
        val tps = checkNotNull(sample)
        evidence.event("forge_tps", mapOf("tps" to tps, "source" to forgeTpsSource))
        return tps
    }

    override fun teleSoakEvent(name: String, fields: Map<String, Any>) { evidence.event(name, fields) }

    private fun kickAndVerify(host: ManagedProcess, name: String, label: String, cursor: ServerConnectionCursor,
                              whileWaiting: () -> Unit = {}) {
        val reason = "$label ${UUID.randomUUID()}"
        cursor.witness.expectKick(reason)
        host.send("kick $name $reason")
        host.waitUntil(responseTimeout, "$name matching final kick and departure") {
            whileWaiting()
            cursor.poll()
            cursor.witness.departed
        }
    }

    override fun disconnectClient() {
        ensureConnected()
        val elapsed = System.nanoTime() - connectedSince
        check(connectedSince >= 0 && elapsed >= Duration.ofSeconds(replay?.remainingSeconds(request)
            ?: request.connectedDuration.seconds).toNanos()) { "connected interval was shorter than requested" }
        kickAndVerify(server!!, username, "Session complete", connection)
        client!!.close()
        connection.poll()
        disconnected = true
        display!!.close()
        evidence.event("connected_interval_complete", mapOf("actual_seconds" to elapsed / 1_000_000_000.0))
        evidence.event("client_disconnected")
    }

    override fun saveAndStopServer() {
        check(disconnected) { "disconnect the client before stopping the server" }
        stopAndSaveServer(server!!, serverLog)
        stopped = true
        evidence.event("server_saved_and_stopped")
    }

    override fun validate() {
        check(disconnected && stopped) { "incomplete lifecycle" }
        val data = serverRoot.resolve("world/level.dat")
        validateWorldSave(data)
        val crashes = Files.walk(fixture).use { files ->
            files.filter { Files.isRegularFile(it) && (it.fileName.toString().startsWith("hs_err_pid") ||
                (it.parent?.fileName?.toString() == "crash-reports" && it.fileName.toString().endsWith(".txt"))) }.toList()
        }
        check(crashes.isEmpty()) { "runtime crash artifacts: $crashes" }
        if (request.tier == SessionTier.DIMENSION_FONTS) {
            // Minecraft logs packet-task exceptions and can keep playing with missing chunks.
            val gameLog = clientRoot.resolve("logs/latest.log")
            Files.lines(gameLog).use { lines ->
                val failure = lines.filter { it.contains("[Render thread/") && it.endsWith(": Error executing task on Client") }
                    .findFirst()
                check(failure.isEmpty) { "Client task failed during the Font session: ${failure.get()}; see $gameLog" }
            }
        }
        pair.assertUnchanged()
        evidence.event("validated", mapOf("world_save" to data.toString(), "candidate_hashes_unchanged" to true,
            "log_policy" to "warnings and nonfatal ERROR messages retained as diagnostics, not blanket failures"))
    }

    private fun launchIdentity(process: ManagedProcess): Map<String, Any?> = mapOf("pid" to process.pid)

    private fun processTreeMemory(process: ManagedProcess): Long? = process.trackedPids.mapNotNull(::processMemory).takeIf { it.isNotEmpty() }?.sum()

    private fun processMemory(pid: Long): Long? = runCatching {
        Regex("(?m)^VmRSS:\\s+(\\d+) kB$").find(Path.of("/proc/$pid/status").readText())?.groupValues?.get(1)?.toLong()?.times(1024)
    }.getOrNull()

    fun diagnostics() {
        server?.captureDiagnostics(evidence.directory.resolve("server-failure"))
        client?.captureDiagnostics(evidence.directory.resolve("client-failure"))
        peer?.captureDiagnostics(evidence.directory.resolve("peer-failure"))
    }

    fun recordLogMessages() {
        evidence.event("log_diagnostics", recordLogDiagnostics(evidence.directory,
            runtimeDiagnosticLogs(evidence.directory, heat?.peerLog)))
    }

    override fun close() {
        val resources = mutableListOf<AutoCloseable>()
        peer?.let(resources::add)
        client?.let(resources::add)
        display?.let(resources::add)
        if (!stopped && server?.alive == true) {
            // Best effort graceful shutdown on failure, without hiding the original failure.
            runCatching { server!!.send("stop"); server!!.waitForExit(Duration.ofMinutes(2)) }
        }
        tickObserver?.let(resources::add)
        server?.let(resources::add)
        cleanupFixtures(resources) { result ->
            evidence.event("process_cleanup", result)
        }
    }
}
