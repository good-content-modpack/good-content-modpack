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

    @Test fun serverConfirmedKickStillRequiresListenerAndDepartureForEitherPeer() {
        for (name in listOf("SmokeClient", "HeatPeer")) {
            for (close in listOf(reason, "Disconnected")) {
                val witness = PlayerConnectionLog(name)
                witness.append(line("$name joined the game"))
                witness.expectKick(reason)
                val ack = line("Kicked $name: $reason")
                witness.append(ack.dropLast(3))
                witness.append(ack.takeLast(3) + line("$name lost connection: $close", "ServerGamePacketListenerImpl"))
                assertFalse(witness.departed)
                witness.append(line("$name left the game"))
                assertTrue(witness.departed)
            }
        }
    }

    @Test fun exactListenerReasonAllowsOneMatchingCommandReceiptEvenAfterDeparture() {
        for (name in listOf("SmokeClient", "HeatPeer")) {
            val ack = line("Kicked $name: $reason")
            val close = line("$name lost connection: $reason", "ServerGamePacketListenerImpl")
            val left = line("$name left the game")
            fun kicked() = PlayerConnectionLog(name).apply {
                append(line("$name joined the game"))
                expectKick(reason)
            }
            for (records in listOf(close + left + ack, close + ack + left, ack + close + left)) {
                val witness = kicked()
                records.chunked(17).forEach(witness::append)
                assertTrue(witness.departed)
                assertThrows(IllegalStateException::class.java) { witness.append(ack) }
            }
            assertThrows(IllegalStateException::class.java) {
                kicked().append(close + left + line("Kicked $name: $reason-old"))
            }
            assertFalse(kicked().apply { append(close + ack) }.departed)
        }
    }

    @Test fun onlyTheRenderThreadFixtureReceiptForThisKickIsProof() {
        val receipt = kickScreenReceipt(reason)
        val record = "[09:04:26] [Render thread] [INFO] gc_session_join.js#25: BC_DISCONNECT_SCREEN $reason"
        assertTrue(receipt.matches(record))
        assertFalse(receipt.matches(record + "-old"))
        assertFalse(receipt.matches(record.replace("Render thread", "Server thread")))
        assertFalse(receipt.matches(record.replace("gc_session_join.js#25:", "[System] [CHAT]")))
        assertFalse(receipt.matches(record.replace("01234567", "99999999")))
    }

    @Test fun genericCallbackBeforeAckNeedsIndependentPeerProofAsWellAsTheExactAckAndDeparture() {
        for (name in listOf("SmokeClient", "HeatPeer")) {
            var rendered = false
            val witness = PlayerConnectionLog(name)
            witness.append(line("$name joined the game"))
            witness.expectKick(reason) { rendered }
            witness.append(line("$name lost connection: Disconnected", "ServerGamePacketListenerImpl"))
            witness.append(line("$name left the game"))
            rendered = true
            assertFalse(witness.departed)
            rendered = false
            witness.append(line("Kicked $name: $reason"))
            assertFalse(witness.departed)
            rendered = true
            assertTrue(witness.departed)
            assertThrows(IllegalStateException::class.java) { witness.append(line("$name joined the game")) }
        }
    }

    @Test fun genericDisconnectRequiresPriorVanillaConfirmationOfThisKick() {
        val name = "SmokeClient"
        val ack = line("Kicked $name: $reason")
        val close = line("$name lost connection: Disconnected", "ServerGamePacketListenerImpl")
        for (records in listOf(
            close + ack, line("Kicked HeatPeer: $reason") + close,
            line("Kicked $name: $reason-old") + close, line("Kicked $name: $reason", "ExampleMod") + close,
            line("<HeatPeer> Kicked $name: $reason") + close, ack + line("$name left the game"),
            ack + line("$name lost connection: Timed out", "ServerGamePacketListenerImpl"),
            ack + close + line("$name left the game") + line("$name joined the game")
        )) {
            val witness = PlayerConnectionLog(name)
            witness.append(line("$name joined the game"))
            witness.expectKick(reason)
            assertThrows(IllegalStateException::class.java) { witness.append(records) }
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
