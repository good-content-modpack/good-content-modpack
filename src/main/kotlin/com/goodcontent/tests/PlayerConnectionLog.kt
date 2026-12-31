package com.goodcontent.tests

/** Startup proof only belongs to the final supervisor launch, never its closed candidate world. */
internal class ServerStartupLog(supervised: Boolean) {
    private var playableLaunch = !supervised
    var ready: Boolean = false
        private set

    fun accept(line: String) {
        check("Failed to start the minecraft server" !in line) { "server failed during startup: $line" }
        if ("launching current world under lifecycle supervision" in line) {
            playableLaunch = true
            ready = false
        } else if (playableLaunch && completion.containsMatchIn(line)) ready = true
    }

    private companion object {
        val completion = Regex("Done \\([0-9.]+s\\)!.*For help")
    }
}

private val serverSay = Regex("""^\[\d{2}:\d{2}:\d{2}(?:\.\d+)?] \[Server thread/INFO] \[minecraft/MinecraftServer]: (?:\[Not Secure] )?\[Server] (.+)$""")

internal fun serverTickReply(line: String, marker: String): Boolean =
    serverSay.matchEntire(line)?.groupValues?.get(1) == marker

/** A connection witness consumes complete server records exactly once, including the final kick. */
internal class PlayerConnectionLog(private val player: String) {
    private enum class Phase { WAITING, ONLINE, KICK_SENT, KICK_CONFIRMED, REASON_SEEN, LEFT }
    private val serverLine = Regex(
        """^\[\d{2}:\d{2}:\d{2}(?:\.\d+)?] \[Server thread/INFO](?: \[([^\r\n]+)])?: (.*)$"""
    )
    private var phase = Phase.WAITING
    private var expectedReason: String? = null
    private var kickAcknowledged = false
    private var tail = ""
    val online get() = phase == Phase.ONLINE
    val departed get() = phase == Phase.LEFT

    fun expectKick(reason: String) {
        check(online && reason.isNotBlank() && '\n' !in reason && '\r' !in reason) { "$player is not ready for a controlled kick" }
        expectedReason = reason
        phase = Phase.KICK_SENT
    }

    fun append(chunk: String) {
        if (chunk.isEmpty()) return
        val text = tail + chunk
        var start = 0
        while (true) {
            val newline = text.indexOf('\n', start)
            if (newline < 0) break
            record(text.substring(start, newline).removeSuffix("\r"))
            start = newline + 1
        }
        tail = text.substring(start)
        check(tail.length <= 65_536) { "oversized unterminated server log record" }
    }

    private fun record(line: String) {
        val match = serverLine.matchEntire(line) ?: return
        val logger = match.groupValues[1].trimEnd('/').substringAfterLast('/').substringAfterLast('.')
        val message = match.groupValues[2]
        val server = logger.isEmpty() || logger == "MinecraftServer" || logger == "PlayerList"
        val listener = logger.isEmpty() || logger == "ServerGamePacketListenerImpl"
        if (server && message == "$player joined the game") {
            check(phase == Phase.WAITING) { "unexpected reconnect of $player" }
            phase = Phase.ONLINE
        } else if (match.groupValues[1] == "minecraft/MinecraftServer" && message.startsWith("Kicked $player: ")) {
            // Vanilla may finish the listener callback (including departure) before
            // logging command success. Without a prior ack only the exact reason can
            // reach REASON_SEEN or LEFT; never retroactively authorize a generic close.
            check(!kickAcknowledged && phase in setOf(Phase.KICK_SENT, Phase.REASON_SEEN, Phase.LEFT) &&
                message == "Kicked $player: $expectedReason") { "unexpected kick for $player: $message" }
            kickAcknowledged = true
            if (phase == Phase.KICK_SENT) phase = Phase.KICK_CONFIRMED
        } else if (listener && message.startsWith("$player lost connection: ")) {
            // Forge can report a generic transport close after the server confirms the exact nonce.
            val confirmed = phase == Phase.KICK_CONFIRMED
            val exact = message == "$player lost connection: $expectedReason"
            val transportClose = confirmed && match.groupValues[1] == "minecraft/ServerGamePacketListenerImpl" &&
                message == "$player lost connection: Disconnected"
            check(((phase == Phase.KICK_SENT || confirmed) && exact) || transportClose) {
                "$player disconnected outside its controlled kick: $message"
            }
            phase = Phase.REASON_SEEN
        } else if (server && message == "$player left the game") {
            check(phase == Phase.REASON_SEEN) { "$player left without the matching controlled kick receipt" }
            phase = Phase.LEFT
        }
    }
}
