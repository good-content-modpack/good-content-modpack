package com.goodcontent.tests.release

import java.nio.ByteBuffer
import java.nio.channels.FileChannel
import java.nio.file.FileAlreadyExistsException
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS
import java.nio.file.Path
import java.nio.file.StandardOpenOption.READ
import java.nio.file.StandardOpenOption.WRITE

/** Publish complete durable bytes at an unused name; no replacement, even under a concurrent writer. */
internal fun publishImmutableFile(path: Path, bytes: ByteArray) {
    val target = path.toAbsolutePath().normalize()
    require(Files.notExists(target, NOFOLLOW_LINKS)) { "refusing existing or unknown immutable claim: $target" }
    val parent = target.parent
    FileChannel.open(parent, READ).use { directory ->
        val temporary = Files.createTempFile(parent, ".${target.fileName}.", ".tmp")
        var primary: Throwable? = null
        try {
            FileChannel.open(temporary, WRITE).use { channel ->
                val input = ByteBuffer.wrap(bytes)
                while (input.hasRemaining()) channel.write(input)
                channel.force(true)
            }
            // A hard link publishes this same-filesystem inode in one atomic
            // no-clobber operation. ATOMIC_MOVE does not promise no replacement.
            Files.createLink(target, temporary)
        } catch (failure: Throwable) {
            val error = if (failure is FileAlreadyExistsException) IllegalArgumentException("refusing existing immutable claim: $target", failure) else failure
            primary = error
            throw error
        } finally {
            try {
                Files.deleteIfExists(temporary)
                directory.force(true)
            } catch (cleanup: Throwable) {
                if (primary == null) throw cleanup
                primary.addSuppressed(cleanup)
            }
        }
    }
}
