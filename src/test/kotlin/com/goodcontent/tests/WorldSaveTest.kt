package com.goodcontent.tests

import org.junit.jupiter.api.Assertions.assertDoesNotThrow
import org.junit.jupiter.api.Assertions.assertThrows
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import java.io.ByteArrayInputStream
import java.io.ByteArrayOutputStream
import java.io.DataOutputStream
import java.nio.file.Files
import java.nio.file.Path
import java.util.zip.GZIPOutputStream

class WorldSaveTest {
    @TempDir lateinit var root: Path
    private fun compressed(bytes: ByteArray): Path = root.resolve("level.dat").also { path ->
        GZIPOutputStream(Files.newOutputStream(path)).use { it.write(bytes) }
    }
    private fun valid(extraData: DataOutputStream.() -> Unit = {}, extraRoot: DataOutputStream.() -> Unit = {}): ByteArray = ByteArrayOutputStream().also { bytes ->
        DataOutputStream(bytes).use {
            it.writeByte(10); it.writeUTF("")
            it.writeByte(10); it.writeUTF("Data")
            it.writeByte(4); it.writeUTF("Time"); it.writeLong(42)
            it.writeByte(8); it.writeUTF("LevelName"); it.writeUTF("世界")
            it.writeByte(9); it.writeUTF("EmptyList"); it.writeByte(0); it.writeInt(0)
            it.extraData()
            it.writeByte(0)
            it.extraRoot()
            it.writeByte(0)
        }
    }.toByteArray()

    @Test fun completeWorldMetadataParses() = assertDoesNotThrow { validateWorldSave(compressed(valid())) }

    @Test fun gzipHeaderAndNonemptyPayloadAreNotEnough() {
        assertThrows(Exception::class.java) { validateWorldSave(compressed(byteArrayOf(10, 0))) }
    }

    @Test fun invalidGzipHeaderClosesTheRawStreamEvenWhenDecoderConstructionFails() {
        val raw = object : ByteArrayInputStream(byteArrayOf(0, 1, 2, 3)) {
            var closed = false
            override fun close() { closed = true; super.close() }
        }
        assertThrows(java.util.zip.ZipException::class.java) { validateWorldSaveStream(raw) }
        assertTrue(raw.closed)
    }

    @Test fun truncatedCompoundCannotPass() {
        assertThrows(Exception::class.java) { validateWorldSave(compressed(valid().dropLast(1).toByteArray())) }
    }

    @Test fun earlierValidDataDoesNotMaskASecondRootDataTag() {
        val emptyCompound = valid(extraRoot = { writeByte(10); writeUTF("Data"); writeByte(0) })
        val wrongType = valid(extraRoot = { writeByte(8); writeUTF("Data"); writeUTF("other") })
        for (bytes in listOf(emptyCompound, wrongType)) {
            assertThrows(IllegalStateException::class.java) { validateWorldSave(compressed(bytes)) }
        }
    }

    @Test fun duplicateDirectMetadataIsRejectedRegardlessOfType() {
        val changedTime = valid(extraData = { writeByte(4); writeUTF("Time"); writeLong(900) })
        val wrongName = valid(extraData = { writeByte(3); writeUTF("LevelName"); writeInt(1) })
        for (bytes in listOf(changedTime, wrongName)) {
            assertThrows(IllegalStateException::class.java) { validateWorldSave(compressed(bytes)) }
        }
    }

    @Test fun unrelatedNestedNamesDoNotCountAsDirectMetadata() {
        val nested = valid(extraData = {
            writeByte(10); writeUTF("Other")
            writeByte(3); writeUTF("Time"); writeInt(0)
            writeByte(4); writeUTF("LevelName"); writeLong(0)
            writeByte(0)
        }, extraRoot = { writeByte(8); writeUTF("LevelName"); writeUTF("unrelated") })
        assertDoesNotThrow { validateWorldSave(compressed(nested)) }
    }

    @Test fun missingWorldDataAndTrailingJunkCannotPass() {
        assertThrows(Exception::class.java) { validateWorldSave(compressed(byteArrayOf(10, 0, 0, 0))) }
        assertThrows(Exception::class.java) { validateWorldSave(compressed(valid() + byteArrayOf(1))) }
    }
}
