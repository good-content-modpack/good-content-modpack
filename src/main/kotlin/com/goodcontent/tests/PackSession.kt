package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.io.OutputStream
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
    val request = SessionRequest(tier, args[2].toLong(), System.getenv("GC_SESSION_STRESS_SEED")?.toLong())
    val validating = System.getenv("GC_PT_VALIDATE") == "1"
    val diagnostic = request.diagnostic(args[5].isNotBlank(), validating)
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
    val evidence = SessionEvidence(root, runId, tier.selector, pair, diagnostic = diagnostic)
    replay?.let { evidence.event("diagnostic_replay_source", mapOf("source_run_id" to it.sourceRunId,
        "source_evidence" to it.sourceEvidence.toString(), "source_candidate_hashes" to it.sourceCandidates,
        "failed_hop" to it.failedHop?.let { hop -> mapOf("dimension" to hop.dimension, "circuit" to hop.circuit) },
        "acceptance_eligible" to false)) }
    val session = PackSession(evidence, request, replay)
    val driver: SessionDriver = session
    require(!tier.isTeleSoak || driver is TeleSoakDriver) {
        "Tele Soak requires actual instrumented server/client dimension and TPS probes; no world was created"
    }
    val failures = SessionFailures()
    try {
        session.prepare()
        runLifecycle(request, session, replay = replay)
    } catch (error: Throwable) {
        failures.record(error)
        failures.attempt(session::diagnostics)
    } finally {
        failures.attempt(session::close)
        failures.attempt(session::recordLogMessages)
        // Mutation is a failure even when another stage has already failed.
        failures.attempt(pair::assertUnchanged)
        failures.attempt { evidence.finish(failures.primary) }
    }
    failures.primary?.let { throw it }
    if (validating) {
        val receipt = evidence.directory.resolve("run.json")
        when (tier.selector) {
            "smoke" -> com.goodcontent.tests.release.validateSmokeEvidence(receipt, runId, pair, started)
            "tele-soak" -> com.goodcontent.tests.release.validateTeleSoakReceipt(receipt, runId, pair, started)
            "overworld-tele-soak" -> com.goodcontent.tests.release.validateOverworldTeleSoakReceipt(receipt, runId, pair, started)
        }
    }
}

internal class SessionFailures {
    var primary: Throwable? = null
        private set

    fun record(error: Throwable) {
        val first = primary
        if (first == null) primary = error
        else if (first !== error) first.addSuppressed(error)
    }

    fun attempt(action: () -> Unit) {
        try { action() } catch (error: Throwable) { record(error) }
    }
}

internal fun stopAndSaveServer(server: ManagedProcess, log: Path, timeout: Duration = Duration.ofMinutes(3)) {
    val offset = Files.size(log)
    // Normal Minecraft stop performs its own complete save. A redundant console flush
    // keeps the tick watchdog active while serializing every chunk a second time.
    server.send("stop")
    check(server.waitForExit(timeout) == 0) { "server did not exit cleanly" }
    check(LogCursor(log, offset).anyFinalLine { "ThreadedAnvilChunkStorage: All dimensions are saved" in it }) {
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

// Keep the inventory at 427 x 240 logical pixels (ceil(1280/3) x 720/3),
// but rasterize fewer software-rendered pixels on the disposable EMI client.
internal fun sessionDisplay(tier: SessionTier, options: String): Pair<String, String> {
    val scale = Regex("(?m)^guiScale:3$")
    return if (tier == SessionTier.EMI_PAGES && scale.containsMatchIn(options))
        "854x480" to options.replace(scale, "guiScale:2")
    else "1280x720" to options
}

internal fun sessionClientOptions(text: String): String {
    // Minecraft 1.20.1 accepts client simulation distances only in [5, 33].
    // Four is valid for the dedicated server, but is rejected by the client codec.
    val settings = mapOf("renderDistance" to "4", "simulationDistance" to "5", "maxFps" to "30",
        "graphicsMode" to "0", "ao" to "false", "entityShadows" to "false")
    return text.lineSequence().joinToString("\n") { line ->
        settings[line.substringBefore(':')]?.let { "${line.substringBefore(':')}:$it" } ?: line
    }
}

// A cold client may reach the menu before the server is playable. Publish the loopback port
// atomically, and replace any previous permission before starting a restored Heat client.
internal fun setSessionJoinPort(client: Path, port: Int) {
    require(port in 0..65535)
    val config = client.resolve("kubejs/config").createDirectories()
    val temp = Files.createTempFile(config, "gc_session_join", ".tmp")
    temp.writeText("""{"port":$port}""")
    Files.move(temp, config.resolve("gc_session_join.json"), java.nio.file.StandardCopyOption.ATOMIC_MOVE,
        java.nio.file.StandardCopyOption.REPLACE_EXISTING)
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
    private var resolution = "1280x720"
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
        private val log = LogCursor(serverLog)
        val witness = PlayerConnectionLog(player)
        fun poll(): Boolean {
            val batch = log.poll()
            batch.lines.forEach { witness.append("$it\n") }
            return log.nextOffset == batch.observedEnd
        }
    }
    private var connectedSince = -1L
    private var teleDimension: String? = null
    private var lastDimensionReceipt: Long? = null
    private var lastFontRefill = -1L
    private var registeredTeleRoster: Set<String> = emptySet()
    private val port = freePort()
    private val displayNumber = freePort() - 6000
    private val displayAddress = "127.0.0.1:$displayNumber"
    private val authority = fixture.resolve("Xauthority")
    private val clientMain = System.getenv("BC_TEST_CLIENT_MAIN")?.let(Path::of)
        ?: Path.of(System.getProperty("user.home"), ".cache/bc/client-launcher")
    private val displayEnvironment = mapOf("DISPLAY" to displayAddress, "XAUTHORITY" to authority.toString(),
        "LIBGL_ALWAYS_SOFTWARE" to "1", "MESA_GL_VERSION_OVERRIDE" to "4.6", "MESA_GLSL_VERSION_OVERRIDE" to "460",
        // A software-rendered soak shares the host with cold world generation. Do not
        // let llvmpipe schedule a raster worker on every server CPU during remote hops.
        "ALSOFT_DRIVERS" to "null", "LP_NUM_THREADS" to "4")
    private val startupTimeout = Duration.ofMinutes(20)
    private lateinit var startupDeadline: ProbeDeadline
    private val responseTimeout = Duration.ofSeconds(60)

    fun prepare() {
        check(System.getProperty("java.specification.version") == "17" && Files.isExecutable(java)) { "Java 17 is required" }
        // Independent ZIPs and disjoint destinations. Own the materializer through
        // extraction, including server-side failures, and retain its original deadline.
        val preparation = bounded(Duration.ofMinutes(30))
        val materializer = listOf("python3", root.resolve("src/main/resources/materialize_client.py").toString(),
            pair.client.toString(), clientRoot.toString())
        val log = evidence.directory.resolve("client-materialization.log")
        ManagedProcess("preparation", materializer, fixture, log).use { clientFiles ->
            serverRoot = ZipContracts.extract(pair.server, fixture.resolve("server"))
            evidence.event("server_extracted")
            check(clientFiles.waitForExit(preparation.requireOpen("client materialization")) == 0) {
                "client materialization failed; see $log"
            }
        }
        evidence.event("fixture_files_ready")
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
        values.setProperty("max-tick-time", (request.tier.tickWatchdogSeconds * 1000).toString()) // Extracted copy only.
        values.setProperty("level-name", "world")
        // Fresh remote chunks in modded Overworld can generate faster than a
        // 9x9 server view can finish; a 5x5 view still loads fresh terrain on
        // every move without pre-generating it or relaxing the TPS threshold.
        val distance = if (request.tier.isTeleSoak) "2" else "4"
        values.setProperty("view-distance", distance)
        values.setProperty("simulation-distance", distance)
        values.setProperty("level-seed", request.worldSeed.toString())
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
        if (request.tier == SessionTier.EMI_PAGES) {
            val scripts = clientRoot.resolve("kubejs/startup_scripts").createDirectories()
            val probe = Files.copy(root.resolve("src/main/resources/emi_page_sweep.js"), scripts.resolve("emi_page_sweep.js"))
            evidence.event("emi_probe_installed", mapOf("sha256" to Hashes.sha256(probe)))
        }
        configureClientProfile()
        val joinScript = Files.copy(root.resolve("src/main/resources/session_join.js"),
            clientRoot.resolve("kubejs/startup_scripts").createDirectories().resolve("gc_session_join.js"))
        evidence.event("join_probe_installed", mapOf("sha256" to Hashes.sha256(joinScript)))
        heat?.install(serverRoot,clientRoot)
        Commands.run(listOf("xauth", "-f", authority.toString(), "add", displayAddress, "MIT-MAGIC-COOKIE-1", UUID.randomUUID().toString().replace("-", "")),
            fixture, evidence.directory.resolve("xauth.log"))
        evidence.event("prepared", mapOf("fresh_world" to true, "restored_epoch" to false, "server_port" to port,
            "level_seed" to request.worldSeed.toString(),
            "visual_profile" to null, "sandbox_sha256" to null, "tick_watchdog_seconds" to request.tier.tickWatchdogSeconds,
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
            val (size, profile) = sessionDisplay(request.tier, sessionClientOptions(options.readText()))
            resolution = size
            options.writeText(profile)
            if (request.tier == SessionTier.EMI_PAGES) evidence.event("emi_display", mapOf("resolution" to size))
        }
        val dh = clientRoot.resolve("config/DistantHorizons.toml")
        if (Files.isRegularFile(dh)) dh.writeText(sessionClientDhOptions(dh.readText()))
    }

    override fun startServer() {
        check(server == null) { "server may only start once" }
        startupDeadline = bounded(startupTimeout)
        // Keep the graphics probe inside the startup budget, but don't race it
        // against Forge's parallel class loading and memory allocation on either boot.
        prepareDisplay()
        startupDeadline.requireOpen("display preflight")
        server = ManagedProcess("server", listOf("./run.sh", "nogui"), serverRoot, serverLog,
            mapOf("BC_JAVA" to java.toString()))
        tickObserver = TickStallMonitor(server!!.pid, serverRoot.resolve("gc-fixture-ticks.bin"),
            evidence.directory.resolve("tick-stalls"), java.resolveSibling("jcmd"), request.tier)
        evidence.event("server_started", launchIdentity(server!!))
    }

    private fun awaitPlayableServer(checkLaunch: () -> Unit) {
        // A supervised world first boots a closed candidate; only its final launch is playable.
        // The current pack has no supervisor and starts Forge directly from run.sh.
        val readiness = ServerStartupLog(supervisedWorldLaunch)
        val cursor = LogCursor(serverLog)
        server!!.waitUntil(startupDeadline.requireOpen("server startup"), "published world server readiness") {
            checkLaunch()
            if (!Files.isRegularFile(serverLog)) return@waitUntil false
            val update = cursor.poll()
            update.lines.forEach(readiness::accept)
            readiness.ready && cursor.nextOffset == update.observedEnd
        }
        // DedicatedServer prints Done before Forge finishes its started hooks. A console
        // command is processed on a subsequent server tick; never race the single login.
        val marker = "BC_READY_${UUID.randomUUID()}"
        val response = LogCursor(serverLog, Files.size(serverLog))
        server!!.send("say $marker")
        server!!.waitUntil(startupDeadline.requireOpen("first playable tick"), "server tick after Forge startup") {
            checkLaunch()
            response.anyLine { serverTickReply(it, marker) }
        }
        probeServerList(port, startupDeadline)
        evidence.event("server_ready", mapOf("marker" to marker, "loopback_status_pong" to true))
    }

    override fun awaitServerReady() {
        if (heat == null) awaitPlayableServer(::checkStartingClients)
        if (request.tier.isTeleSoak) captureDimensionRegistry()
        checkStartingClients()
        if (heat != null) {
            // Don't start a third full pack JAR scan while the server watchdog is
            // timing Forge's synchronous language load after the Done message.
            val phase = checkNotNull(pendingHeatPhase)
            check(peer == null && server!!.alive)
            startupDeadline.requireOpen("heat peer launch")
            peer = launchClient(heat.peerRoot, "HeatPeer", heat.peerLog, resolution)
            pendingHeatPhase = null
            evidence.event("heat_peer_started", launchIdentity(peer!!) + mapOf("phase" to phase))
            awaitHeatWindow(peer!!, heat.peerLog)
            checkStartingClients()
        }
        while (!connection.poll()) startupDeadline.requireOpen("pre-login log drain")
        check(!connection.witness.online) { "client joined before login was released" }
        setSessionJoinPort(clientRoot, port)
        evidence.event("client_login_released", mapOf("username" to username))
    }

    private fun checkStartingClients() {
        check(display!!.alive && client!!.alive) { "display or client exited during startup; see $clientLog" }
        check(peer?.alive != false) { "HeatPeer exited during startup; see peer.log" }
    }

    private fun prepareDisplay() {
        check(display == null) { "display may only launch once per boot" }
        // Cold llvmpipe demand paging can stall both Xvfb and the first GLX context.
        // Stream installed libraries sequentially before either process faults them in.
        // This is charged to the same boot deadline, not a second GL probe or retry.
        val mesa = Path.of("/usr/lib/x86_64-linux-gnu")
        if (Files.isDirectory(mesa)) {
            val start = System.nanoTime()
            var bytes = 0L
            Files.newDirectoryStream(mesa, "{libLLVM.so.*,libgallium-*.so,libGLX_mesa.so.0}").use { libraries ->
                for (library in libraries) if (Files.isRegularFile(library) && Files.isReadable(library)) {
                    startupDeadline.requireOpen("Mesa library preparation")
                    bytes += Files.newInputStream(library).use { it.transferTo(OutputStream.nullOutputStream()) }
                }
            }
            evidence.event("mesa_libraries_read", mapOf("bytes" to bytes, "elapsed_ms" to (System.nanoTime()-start)/1_000_000))
            startupDeadline.requireOpen("Mesa library preparation")
        }
        // TCP + an explicit cookie avoids X11 sockets/lock files in /tmp.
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
    }

    private var pendingHeatPhase: String? = null

    override fun startClients(heatPhase: String?) {
        check(client == null && peer == null && pendingHeatPhase == null) { "clients may only launch once per boot" }
        check((heatPhase != null) == (heat != null)) { "incorrect client population" }
        // A busy server bootstrap can starve Forge's ten-second GLFW window
        // initialization. For the two-client fixture, serialize just the startup
        // barriers, not the connected trial, without resetting the boot deadline.
        if (heat != null) {
            awaitPlayableServer { check(display!!.alive) { "display exited before Heat startup" } }
            // First ShipSavedData serialization loads Jackson/Kotlin reflection classes.
            // Exercise it under the normal watchdog before two cold Forge resource reloads
            // can overlap it. Do not flush, suppress autosaves or credit this as restart proof.
            val response = LogCursor(serverLog, Files.size(serverLog))
            server!!.send("save-all")
            server!!.waitUntil(startupDeadline.requireOpen("Heat initial save"), "Heat initial save") {
                check(display!!.alive) { "display exited during Heat initial save" }
                response.anyLine { "[Server thread/INFO]" in it && "Saved the game" in it }
            }
            evidence.event("heat_initial_save_complete")
        }
        check(display!!.alive) { "display exited before client launch" }
        client = launchClient(clientRoot, username, clientLog, resolution)
        evidence.event("client_started", launchIdentity(client!!) + mapOf("username" to username))
        if (heat != null) {
            // Never overlap the two GLFW initializations on the same software display.
            awaitHeatWindow(client!!, clientLog)
            pendingHeatPhase = checkNotNull(heatPhase)
        }
    }

    private fun awaitHeatWindow(process: ManagedProcess, log: Path) {
        val launch = LogCursor(log)
        var handedOff = false
        process.waitUntil(startupDeadline.requireOpen("Forge window"), "Forge game window in $log") {
            check(server!!.alive) { "server exited during client launch" }
            checkStartingClients()
            launch.anyLine { line ->
                check("Timed out trying to setup the Game Window" !in line) { "Forge window timed out; see $log" }
                if ("ModLauncher running:" in line) handedOff = true
                handedOff && "GL info:" in line
            }
        }
    }

    private fun launchClient(clientRoot: Path, username: String, clientLog: Path, resolution: String): ManagedProcess {
        setSessionJoinPort(clientRoot, 0)
        val manifest = jacksonObjectMapper().readTree(fixture.resolve("client-manifest.json").toFile())
        val mc = manifest.path("minecraft").path("version").asText()
        val loader = manifest.path("minecraft").path("modLoaders").single { it.path("primary").asBoolean() }.path("id").asText()
        require(mc == "1.20.1" && loader.startsWith("forge-")) { "unsupported client manifest loader: $mc/$loader" }
        val offlineId = UUID.nameUUIDFromBytes("OfflinePlayer:$username".toByteArray()).toString().replace("-", "")
        // The full client's initial resource reload nearly exhausted the former 4 GiB Smoke heap
        // and stalled the first login until Minecraft's 30-second network read timeout fired.
        // Use the existing Tele Soak heap for every tier; no continuity or TPS gate changes.
        val jvm = "-Xms2G -Xmx8G -XX:+UseG1GC -Dfile.encoding=UTF-8 -Djava.net.preferIPv6Addresses=false" +
            (if (heat != null) " -Dbc.heat.fixture=true -XX:ActiveProcessorCount=4" else "")
        val launcher = listOf("pipx", "run", "--spec", "portablemc==4.4.1", "portablemc")
        return ManagedProcess(if (username == "HeatPeer") "heat-peer" else "client", launcher + listOf(
            "--main-dir", clientMain.toString(), "--work-dir", clientRoot.toString(), "--timeout", "120", "start", "--jvm", java.toString(),
            "--jvm-args=$jvm", "--resolution", resolution, "-u", username, "-i", offlineId,
            "forge:$mc-${loader.removePrefix("forge-")}"), clientRoot, clientLog,
            displayEnvironment)
    }

    override fun awaitClientJoined() {
        server!!.waitUntil(startupTimeout, "real client join") {
            checkStartingClients()
            connection.poll() && connection.witness.online
        }
        joined = true
        evidence.event("client_joined")
        if (request.tier == SessionTier.SMOKE) {
            // A chat receipt alone can arrive before the first DH render pass.
            val gameLog = clientRoot.resolve("logs/latest.log")
            val cursor = LogCursor(gameLog)
            var receipt: String? = null
            client!!.waitUntil(Duration.ofMinutes(3), "Distant Horizons in-world renderer setup; see $gameLog") {
                ensureConnected()
                if (!Files.isRegularFile(gameLog)) return@waitUntil false
                receipt = cursor.poll().lines.firstOrNull { it.contains("[Render thread/INFO]") && it.endsWith(": Renderer setup complete") }
                receipt != null
            }
            evidence.event("dh_renderer_ready", mapOf("line" to receipt))
            if (System.getenv("GC_PT_DUMP") != null) {
                val clientDump = clientRoot.resolve("pt-client.json")
                val serverDump = serverRoot.resolve("pt-server.json")
                check(!Files.exists(clientDump) && !Files.exists(serverDump)) { "stale PT inventory" }
                Files.createFile(clientRoot.resolve("pt-request"))
                server!!.send("runtimedata pt-inventory")
                server!!.waitUntil(Duration.ofMinutes(3), "connected PT registry inventories") {
                    ensureConnected()
                    Files.isRegularFile(clientDump) && Files.isRegularFile(serverDump)
                }
                for (file in listOf(clientDump, serverDump)) {
                    Files.copy(file, evidence.directory.resolve(file.fileName))
                }
                evidence.event("pt_inventory_saved")
            }
        }
    }

    override fun ensureConnected() {
        check(joined && !disconnected && server!!.alive && client!!.alive && display!!.alive) { "session process exited or client is not connected" }
        check(connection.poll() && connection.witness.online) { "client is not inside the required connected interval" }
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

    private class PendingHeartbeat(val budget: ProbeDeadline, val poll: () -> Boolean)

    private fun heartbeatFor(dimension: String?, deadline: ProbeDeadline? = null) {
        val pending = beginHeartbeat(dimension, deadline)
        client!!.waitUntil(pending.budget.requireOpen("fresh client heartbeat"), "fresh client heartbeat") {
            ensureConnected()
            pending.poll()
        }
    }

    private fun beginHeartbeat(dimension: String?, deadline: ProbeDeadline?): PendingHeartbeat {
        ensureConnected()
        val duration = if (connectedSince < 0) startupTimeout else responseTimeout
        val freshness = if (dimension != null && dimension == teleDimension) dimensionReceiptDeadline(dimension) else null
        val budget = bounded(duration, deadline).earlier(freshness)
        budget.requireOpen("fresh client receipt for ${dimension ?: "arrival"}")
        val marker = "BC_SESSION_${UUID.randomUUID().toString().replace("-", "") }"
        val response = LogCursor(clientLog, if (Files.isRegularFile(clientLog)) Files.size(clientLog) else 0L)
        val command = if (dimension == null) "execute as $username run tellraw @s {\"text\":\"$marker\"}"
            else "execute as $username at @s if dimension $dimension run tellraw @s {\"text\":\"$marker\"}"
        server!!.send(command)
        return PendingHeartbeat(budget, poll@{
            budget.requireOpen("fresh client heartbeat $marker")
            if (!response.anyLine { marker in it }) return@poll false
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
            true
        })
    }

    override fun testHeat(phase: String) {
        val suite = requireNotNull(heat)
        val host = requireNotNull(server)
        val second = requireNotNull(peer)
        val peerConnection = ServerConnectionCursor("HeatPeer")
        checkStartingClients()
        setSessionJoinPort(suite.peerRoot, port)
        evidence.event("client_login_released", mapOf("username" to "HeatPeer", "phase" to phase))
        fun pollPeer(): Boolean {
            ensureConnected()
            check(second.alive) { "HeatPeer exited" }
            return peerConnection.poll()
        }
        fun connected() {
            check(pollPeer() && peerConnection.witness.online) { "HeatPeer is not inside the required connected interval" }
        }
        host.waitUntil(startupTimeout, "HeatPeer join") { pollPeer() && peerConnection.witness.online }
        val marker = "BC_HEAT_${UUID.randomUUID()}"
        val response = LogCursor(suite.peerLog, Files.size(suite.peerLog))
        host.send("execute as HeatPeer run tellraw @s {\"text\":\"$marker\"}")
        second.waitUntil(startupTimeout, "HeatPeer heartbeat") { connected(); response.anyLine { marker in it } }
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
            val response = LogCursor(serverLog, Files.size(serverLog))
            server!!.send(command)
            var receipt: MatchResult? = null
            server!!.waitUntil(responseTimeout, "$command: $pattern") {
                ensureConnected()
                val fresh = response.poll().lines
                check(fresh.none { "BC_FONT_HARNESS_ENTER_FAILED" in it }) { "Font entry failed: $command; see $serverLog" }
                receipt = fresh.firstNotNullOfOrNull(pattern::find)
                receipt != null
            }
            return requireNotNull(receipt)
        }
        val weights = probe("font audit", Regex("Font candidate weights: ([^\\r\\n]+)$")).groupValues[1]
        DimensionFonts.requireAudit(weights)
        evidence.event("font_roster", mapOf("audit" to weights, "destinations" to DimensionFonts.destinations))
        heartbeatFor(overworld)
        // This fresh-world travel fixture must not depend on finding a sturdy
        // natural surface two blocks diagonally from a random spawn. Keep every
        // existing block; stage the player once, before any measured round trip.
        val spawn = readPlayerLanding()
        val sx = kotlin.math.floor(spawn.x).toInt()
        val sz = kotlin.math.floor(spawn.z).toInt()
        val floor = DimensionFonts.padY(spawn.y)
        val feet = floor + 1
        server!!.send("fill ${sx-2} $floor ${sz-2} ${sx+10} $floor ${sz+10} minecraft:bedrock keep")
        val ready = "BC_FONT_PAD_${UUID.randomUUID()}"
        probe("execute as $username if block $sx $floor $sz minecraft:bedrock if block $sx $feet $sz minecraft:air " +
            "if block $sx ${feet+1} $sz minecraft:air run say $ready", Regex("\\[$username] $ready"))
        server!!.send("tp $username ${sx + 0.5} $feet ${sz + 0.5}")
        heartbeatFor(overworld)
        check(readPlayerLanding().y == feet.toDouble()) { "Font fixture pad landing failed" }
        evidence.event("font_fixture_pad", mapOf("x" to sx, "y" to floor, "z" to sz, "spawn_y" to spawn.y))
        for ((font, destination) in DimensionFonts.destinations) {
            evidence.event("font_case_started", mapOf("font" to font, "destination" to destination))
            val asPlayer = "execute as $username at @s run font"
            val began = System.nanoTime()
            val entry = DimensionFonts.enter(font, username, waitForCensus = {
                check(System.nanoTime() - began < Duration.ofMinutes(4).toNanos()) { "Aether landing census timed out" }
                Thread.sleep(1000)
                heartbeatFor(overworld)
            }) { command, pattern -> probe("$asPlayer $command", pattern) }
            val (x, y, z) = entry.destructured
            heartbeatFor(destination)
            probe("$asPlayer harness_return", Regex(
                "BC_FONT_HARNESS_RETURN player=$username template=$font seal=[^\\r\\n]+ destination=minecraft:overworld(?:\\s|$)"))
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
        // The last return receipt can be queued behind a long client dimension reload.
        // Verify continued play after that backlog, not just delivery of the queued marker,
        // before initiating the controlled kick. Keep the same strict departure witness.
        val settle = bounded(responseTimeout)
        heartbeatFor(overworld, settle)
        repeat(5) {
            Thread.sleep(1000)
            ensureConnected()
        }
        heartbeatFor(overworld, settle)
        probe("font list_runs", Regex("No active or pending font runs\\."))
        evidence.event("font_return_settled", mapOf("dimension" to overworld))
    }

    override fun registeredDimensions(progress: () -> Unit): List<String> {
        progress()
        ensureConnected()
        // Both connected probes must independently confirm the pre-join registry.
        val nonce = UUID.randomUUID().toString().replace("-", "")
        val response = LogCursor(serverLog, Files.size(serverLog))
        server!!.send("runtimedata level-roster $nonce")
        var fresh: List<String>? = null
        server!!.waitUntil(responseTimeout, "fresh native level roster (requires candidate Recipe Exporter support)") {
            progress()
            ensureConnected()
            fresh = TeleSoakProbes.levelReply(response.poll().lines, nonce)
            fresh != null
        }
        val ids = requireNotNull(fresh)
        require(ids.toSet() == registeredTeleRoster) { "connected level keys differ from the fresh dimension registry" }
        evidence.event("live_dimension_probe", mapOf("dimensions" to ids, "nonce" to nonce,
            "method" to "fresh_native_level_keys", "levels_verified" to ids.size))
        return ids
    }

    private fun captureDimensionRegistry() {
        // The full LevelStem snapshot also exports every recipe on the server
        // thread. Do that before joining, never inside the client heartbeat window.
        check(!joined && !connection.witness.online && registeredTeleRoster.isEmpty())
        val output = serverRoot.resolve("generated/runtime-dumps")
        val completion = output.resolve("snapshot.json")
        val previous = if (Files.isRegularFile(completion))
            jacksonObjectMapper().readTree(completion.toFile()).path("snapshot_id").asText() else ""
        // The fresh source-built diagnostics provider enumerates MinecraftServer.levelKeys(),
        // including progression-gated dimensions. No hand-maintained destination whitelist.
        server!!.send("runtimedata dump")
        server!!.waitUntil(Duration.ofMinutes(3), "fresh live dimension registry snapshot") {
            Files.isRegularFile(completion) && runCatching {
                jacksonObjectMapper().readTree(completion.toFile()).path("snapshot_id").asText() != previous &&
                    TeleSoakProbes.dimensions(output).isNotEmpty()
            }.getOrDefault(false)
        }
        val copy = evidence.directory.resolve("dimension-registry-0")
        copy.createDirectories()
        Files.copy(completion, copy.resolve("snapshot.json"))
        Files.copy(output.resolve("dimensions.json"), copy.resolve("dimensions.json"))
        val ids = TeleSoakProbes.dimensions(copy)
        registeredTeleRoster = ids.toSet()
        evidence.event("dimension_registry_snapshot", mapOf("dimensions" to ids, "snapshot" to copy.toString(),
            "snapshot_sha256" to Hashes.sha256(copy.resolve("snapshot.json")),
            "dimensions_sha256" to Hashes.sha256(copy.resolve("dimensions.json"))))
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
            val response = LogCursor(serverLog, Files.size(serverLog))
            server!!.send("execute as $username if entity @s[gamemode=spectator] run say $marker")
            server!!.waitUntil(responseTimeout, "safe spectator mode for remote ungenerated chunk hops") {
                ensureConnected()
                response.anyLine { marker in it }
            }
            evidence.event("remote_hop_profile", mapOf("gamemode" to "spectator", "terrain_pre_generated" to false,
                "target_spacing_blocks" to TELE_SOAK_TARGET_SPACING_BLOCKS, "minimum_observed_spacing_blocks" to TELE_SOAK_MIN_SPACING_BLOCKS))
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
            val response = LogCursor(serverLog, Files.size(serverLog))
            server!!.send("execute as $username run font harness_abandon")
            val budget = bounded(responseTimeout, deadline)
            server!!.waitUntil(budget.requireOpen("Font abandonment"), "Font abandonment before fresh hop to $dimension") {
                ensureConnected()
                response.anyLine { "BC_FONT_HARNESS_ABANDON player=$username " in it }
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
        val response = LogCursor(clientLog, offset)
        budget.requireOpen("arrival in $dimension")
        server!!.send("execute as $username at @s if dimension $dimension$positionClause run tellraw @s {\"text\":\"$marker\"}")
        client!!.waitUntil(budget.requireOpen("arrival in $dimension"), "server dimension and current client arrival in $dimension") {
            ensureConnected()
            progress(budget)
            response.anyLine { marker in it }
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
        check(distance == null || distance >= TELE_SOAK_MIN_SPACING_BLOCKS) {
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
        val response = LogCursor(serverLog, Files.size(serverLog))
        server!!.send("data get entity $username Pos")
        val pattern = Regex("has the following entity data: \\[([-+0-9.eE]+)d, ([-+0-9.eE]+)d, ([-+0-9.eE]+)d]")
        var observation: MatchResult? = null
        server!!.waitUntil(budget.requireOpen("fresh server-side player position"), "fresh server-side player position") {
            ensureConnected()
            progress()
            observation = response.poll().lines.firstNotNullOfOrNull(pattern::find)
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
            val response = LogCursor(serverLog, Files.size(serverLog))
            server!!.send("execute as $username run font harness_refill")
            server!!.waitUntil(budget.requireOpen("active Font charge replenishment"), "active Font charge replenishment in $dimension") {
                ensureConnected()
                response.anyLine { "BC_FONT_HARNESS_REFILL player=$username " in it }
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
        val response = ForgeTpsReply(LogCursor(serverLog, Files.size(serverLog)))
        server!!.send("forge tps")
        // Keep polling the console while the dimension-qualified client reply is
        // outstanding, without extending the console, client or hop deadlines.
        val watch = TpsWhileProvingClient(System::nanoTime, budget, System.nanoTime() + Duration.ofSeconds(8).toNanos(),
            response::poll) { beginHeartbeat(teleDimension, budget).poll }
        var sample: Double? = null
        server!!.waitUntil(budget.requireOpen("fresh Forge TPS sample"), "fresh Forge overall TPS sample and pending client proof") {
            ensureConnected()
            sample = watch.poll()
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
        val peerOutput = if (name == username) clientLog else requireNotNull(heat).peerLog
        val screen = LogCursor(peerOutput, Files.size(peerOutput))
        val receipt = kickScreenReceipt(reason)
        cursor.witness.expectKick(reason) {
            screen.anyLine(receipt::matches).also { matched ->
                if (matched) evidence.event("kick_screen_confirmed", mapOf("username" to name, "reason" to reason))
            }
        }
        host.send("kick $name $reason")
        host.waitUntil(responseTimeout, "$name matching final kick and departure") {
            whileWaiting()
            cursor.poll() && cursor.witness.departed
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
