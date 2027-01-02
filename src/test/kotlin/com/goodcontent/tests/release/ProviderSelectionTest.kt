package com.goodcontent.tests.release

import com.goodcontent.tests.Hashes
import org.junit.jupiter.api.Assertions.*
import org.junit.jupiter.api.Test
import org.junit.jupiter.api.io.TempDir
import org.objectweb.asm.ClassWriter
import org.objectweb.asm.Opcodes
import java.nio.file.Files
import java.nio.file.Path
import java.util.jar.JarEntry
import java.util.jar.JarOutputStream

class ProviderSelectionTest {
    @TempDir lateinit var root: Path

    private fun jar(name: String, owner: String, export: String, call: Boolean = false): Path {
        val writer = ClassWriter(0)
        writer.visit(Opcodes.V17, Opcodes.ACC_PUBLIC, owner, null, "java/lang/Object", null)
        val method = writer.visitMethod(Opcodes.ACC_PUBLIC or Opcodes.ACC_STATIC, export, "()V", null, null)
        method.visitCode()
        if (call) method.visitMethodInsn(Opcodes.INVOKESTATIC, "Provider", "entry", "()V", false)
        method.visitInsn(Opcodes.RETURN)
        method.visitMaxs(0, 0)
        method.visitEnd()
        writer.visitEnd()
        return root.resolve(name).also { path ->
            JarOutputStream(Files.newOutputStream(path)).use {
                it.putNextEntry(JarEntry("$owner.class")); it.write(writer.toByteArray()); it.closeEntry()
                it.putNextEntry(JarEntry("META-INF/mods.toml"))
                it.write("[[mods]]\nmodId=\"a\"\ndisplayName=\"Example\"\n".toByteArray())
                it.closeEntry()
            }
        }
    }

    @Test fun unchangedConsumerBlocksIncompatibleProviderWithoutForcingARebuild() {
        val prior = jar("old.jar", "Provider", "entry")
        val changed = jar("new.jar", "Provider", "removed")
        val consumer = jar("consumer.jar", "Consumer", "use", true)
        fun built(name: String, file: Path, mode: String) = BuiltMod(ActiveMod(name, name, "$name.jar", emptyList()),
            "revision", file, Hashes.sha256(file), mode)
        val selection = mapOf("a" to mapOf("previousHash" to Hashes.sha256(prior), "previousArtifact" to prior.toString(),
            "mode" to "build"), "b" to mapOf("mode" to "sealed"))
        fun validate(file: Path, mode: String = "sealed") = checkProviderLinkage(
            listOf(built("a", file, "rebuilt"), built("b", consumer, if (mode == "build") "rebuilt" else "reused")),
            selection + ("b" to mapOf("mode" to mode)))
        validate(prior)
        for (mode in listOf("sealed", "cached", "build")) {
            val failure = assertThrows(IllegalArgumentException::class.java) { validate(changed, mode) }
            assertTrue(failure.message!!.contains("Provider.entry"))
        }
    }

    @Test fun reproducingImmutableLabelsUsesFreshClassBytesAndOriginalStamp() {
        val mod = ActiveMod("a", "a", "a.jar", emptyList())
        val sealed = jar("sealed.jar", "Provider", "entry")
        annotateJar(sealed, mod, "original", "previous-schema", "0.0.1")
        val expected = Hashes.sha256(sealed)
        val fresh = jar("fresh.jar", "Provider", "entry")
        assertEquals("original", reproduceRuntime(fresh, sealed, mod, "0.0.1", expected))
        assertEquals(expected, Hashes.sha256(fresh))
        val drift = jar("drift.jar", "Provider", "changed")
        assertThrows(IllegalArgumentException::class.java) { reproduceRuntime(drift, sealed, mod, "0.0.1", expected) }
        assertThrows(IllegalArgumentException::class.java) { reproduceRuntime(fresh, sealed, mod, "0.0.2", expected) }
        assertEquals(expected, Hashes.sha256(sealed))
    }

    @Test fun noFingerprintFallbackCanOverrideASealedDecisionOrDigest() {
        val mod = ActiveMod("a", "a", "a.jar", emptyList())
        Files.createDirectories(root.resolve("mods"))
        val jar = jar("mods/a.jar", "Provider", "entry")
        annotateJar(jar, mod, "prior", "old-fingerprint", "0.0.1")
        val input = SourceUpdate("a", "a.jar", "new", "prior", "changed")
        val row = mapOf("mode" to "sealed", "commit" to "prior", "sha256" to Hashes.sha256(jar))
        assertEquals("same", selectedUpdate(root, mod, input, row, "0.0.1", false).status)
        assertEquals("restamp", selectedUpdate(root, mod, input, row, "0.0.2", false).status)
        assertThrows(IllegalArgumentException::class.java) { selectedUpdate(root, mod, input, row, null, true) }
        Files.writeString(jar, "drift")
        assertThrows(IllegalArgumentException::class.java) { selectedUpdate(root, mod, input, row, null, false) }
    }
}
