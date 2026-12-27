package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test

class PlayerConnectionLogTest {
    private fun line(message: String, logger: String = "MinecraftServer") =
        "[12:46:19] [Server thread/INFO] [minecraft/$logger]: $message\r\n"
    private val reason = "Session complete 01234567"

    @Test fun fragmentedKickAndDepartureAreBothRequiredForEitherPeer() {
        for (name in listOf("SmokeClient", "HeatPeer")) {
            val witness = PlayerConnectionLog(name)
            val join = line("$name joined the game")
            witness.append(join.dropLast(1))
            assertFalse(witness.online)
            witness.append(join.takeLast(1))
            assertTrue(witness.online)
            witness.expectKick(reason)
            val kick = line("$name lost connection: $reason", "ServerGamePacketListenerImpl")
            witness.append(kick.take(49))
            witness.append(kick.drop(49))
            assertFalse(witness.departed)
            val left = line("$name left the game")
            witness.append(left.dropLast(1))
            assertFalse(witness.departed)
            witness.append(left.takeLast(1))
            assertTrue(witness.departed)
        }
    }

    @Test fun earlierUnrelatedDepartureOrLaterReconnectCannotPass() {
        val name = "HeatPeer"
        fun kicked() = PlayerConnectionLog(name).apply {
            append(line("$name joined the game"))
            expectKick(reason)
        }
        assertThrows(IllegalStateException::class.java) { kicked().append(line("$name left the game")) }
        assertThrows(IllegalStateException::class.java) {
            kicked().append(line("$name lost connection: Disconnected", "ServerGamePacketListenerImpl"))
        }
        assertThrows(IllegalStateException::class.java) {
            kicked().append(line("$name lost connection: $reason", "ServerGamePacketListenerImpl") +
                line("$name left the game") + line("$name joined the game"))
        }
        val early = PlayerConnectionLog(name)
        early.append(line("$name joined the game"))
        assertThrows(IllegalStateException::class.java) {
            early.append(line("$name lost connection: $reason", "ServerGamePacketListenerImpl"))
        }
    }

    @Test fun chatAndOtherPlayerDoNotProduceKickEvidence() {
        val witness = PlayerConnectionLog("HeatPeer")
        witness.append(line("HeatPeer joined the game"))
        witness.expectKick(reason)
        witness.append(line("<HeatPeer> HeatPeer lost connection: $reason"))
        witness.append(line("HeatPeer lost connection: $reason", "ExampleMod"))
        witness.append(line("SmokeClient lost connection: $reason", "ServerGamePacketListenerImpl"))
        witness.append(line("SmokeClient left the game"))
        assertFalse(witness.departed)
        assertThrows(IllegalStateException::class.java) { witness.append(line("HeatPeer left the game")) }
    }
}
