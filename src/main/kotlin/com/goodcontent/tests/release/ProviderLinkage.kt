package com.goodcontent.tests.release

import com.goodcontent.tests.Hashes
import org.objectweb.asm.ClassReader
import org.objectweb.asm.ClassVisitor
import org.objectweb.asm.ClassWriter
import org.objectweb.asm.FieldVisitor
import org.objectweb.asm.MethodVisitor
import org.objectweb.asm.Opcodes
import org.objectweb.asm.commons.ClassRemapper
import org.objectweb.asm.commons.Remapper
import java.nio.file.Path
import java.util.jar.JarFile

private fun classes(path: Path, consume: (ClassReader) -> Unit) {
    JarFile(path.toFile()).use { jar ->
        for (entry in jar.entries()) {
            if (entry.name.endsWith(".class") && !entry.name.startsWith("META-INF/")) {
                jar.getInputStream(entry).use { consume(ClassReader(it)) }
            }
        }
    }
}

private fun surface(path: Path): Map<String, Int> = buildMap {
    classes(path) { reader ->
        val owner = reader.className
        put(owner, reader.access)
        reader.accept(object : ClassVisitor(Opcodes.ASM9) {
            override fun visitField(access: Int, name: String, descriptor: String, signature: String?, value: Any?): FieldVisitor? {
                put("$owner.$name:$descriptor", access)
                return null
            }
            override fun visitMethod(access: Int, name: String, descriptor: String, signature: String?, exceptions: Array<out String>?): MethodVisitor? {
                put("$owner.$name$descriptor", access)
                return null
            }
        }, ClassReader.SKIP_CODE or ClassReader.SKIP_DEBUG or ClassReader.SKIP_FRAMES)
    }
}

private fun visibility(flags: Int) = when {
    flags and Opcodes.ACC_PUBLIC != 0 -> 3
    flags and Opcodes.ACC_PROTECTED != 0 -> 2
    flags and Opcodes.ACC_PRIVATE != 0 -> 0
    else -> 1
}

// Direct JVM references, including descriptors and bootstrap handles. Reflection,
// mixins and gameplay contracts still require the independent verification suites.
internal fun checkProviderLinkage(built: List<BuiltMod>, selection: Map<String, Map<String, String>>) {
    val removed = mutableMapOf<String, String>()
    for (provider in built) {
        val name = provider.definition.repository
        val decision = selection.getValue(name)
        val old = decision["previousArtifact"]?.let { Path.of(it) } ?: continue
        require(Hashes.sha256(old) == decision["previousHash"]) { "changed ABI baseline for $name" }
        val after = surface(provider.jar)
        for ((symbol, flags) in surface(old)) {
            if (visibility(flags) == 0) continue
            val next = after[symbol]
            if (next == null || visibility(next) < visibility(flags) ||
                (flags xor next) and (Opcodes.ACC_STATIC or Opcodes.ACC_INTERFACE) != 0 ||
                (flags.inv() and next and Opcodes.ACC_ABSTRACT) != 0) removed[symbol] = name
        }
    }
    if (removed.isEmpty()) return
    for (consumer in built) {
        val name = consumer.definition.repository
        // Even a newly staged JAR can contain verified classes compiled before the API changed.
        val references = object : Remapper() {
            private fun checkSymbol(symbol: String) {
                val provider = removed[symbol] ?: return
                require(provider == name) {
                    "Incompatible provider $provider: $name still references $symbol. Fix the source before releasing."
                }
            }
            override fun map(internalName: String) = internalName.also { checkSymbol(it) }
            override fun mapFieldName(owner: String, field: String, descriptor: String) =
                field.also { checkSymbol("$owner.$field:$descriptor") }
            override fun mapMethodName(owner: String, method: String, descriptor: String) =
                method.also { checkSymbol("$owner.$method$descriptor") }
        }
        classes(consumer.jar) { it.accept(ClassRemapper(ClassWriter(0), references), ClassReader.SKIP_DEBUG) }
    }
}
