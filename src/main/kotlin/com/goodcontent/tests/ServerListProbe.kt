package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.io.DataInputStream
import java.io.DataOutputStream
import java.net.InetSocketAddress
import java.net.Socket

// Like opening Multiplayer before joining. A console tick can precede cold Netty
// initialization by tens of seconds. STATUS never enters LOGIN or creates a player.
internal fun probeServerList(port: Int, deadline: ProbeDeadline) {
    fun remaining() = deadline.requireOpen("loopback server list").toMillis().coerceAtLeast(1).toInt()
    Socket().use { socket ->
        socket.connect(InetSocketAddress("127.0.0.1", port), remaining())
        val output = DataOutputStream(socket.getOutputStream().buffered())
        val input = DataInputStream(socket.getInputStream().buffered())
        // 1.20.1 handshake: packet 0, protocol 763 (VarInt), address, port, state 1 (STATUS).
        output.write(byteArrayOf(16, 0, 0xfb.toByte(), 5, 9))
        output.writeBytes("127.0.0.1")
        output.writeShort(port)
        output.writeByte(1)
        output.write(byteArrayOf(1, 0)) // status request
        output.flush()
        socket.soTimeout = remaining()
        val frame = ByteArray(input.statusLength())
        input.readFully(frame)
        validateServerList(frame)
        val nonce = System.nanoTime()
        output.write(byteArrayOf(9, 1)) // ping
        output.writeLong(nonce)
        output.flush()
        socket.soTimeout = remaining()
        check(input.readUnsignedByte() == 9 && input.readUnsignedByte() == 1 && input.readLong() == nonce) {
            "Missing matching loopback server list pong"
        }
        deadline.requireOpen("loopback server list")
    }
}

private fun DataInputStream.statusLength(): Int {
    var size = 0
    for (shift in 0..14 step 7) {
        val b = readUnsignedByte()
        size = size or ((b and 127) shl shift)
        if (b < 128) return size
    }
    error("Oversized Minecraft status packet")
}

internal fun validateServerList(frame: ByteArray) {
    val input = DataInputStream(frame.inputStream())
    check(input.readUnsignedByte() == 0) { "Expected a server list response" }
    check(input.statusLength() == input.available()) { "Invalid server list JSON length" }
    val status = jacksonObjectMapper().readTree(input)
    check(status.path("version").path("protocol").asInt() == 763) { "Expected 1.20.1 on the fixture port" }
}
