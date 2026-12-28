package com.goodcontent.tests.release

import com.goodcontent.tests.CandidatePair
import com.goodcontent.tests.Hashes
import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.nio.file.Files
import java.nio.file.Path
import java.time.Instant
import java.security.MessageDigest
import java.util.HexFormat

/** Fingerprint of the same byte array that a tier validator parsed. */
internal class ValidatedRuntimeReceipt private constructor(val path: Path, val sha256: String) {
    companion object {
        fun fromValidatedBytes(path: Path, bytes: ByteArray) = ValidatedRuntimeReceipt(
            path.toAbsolutePath().normalize(), HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)))
    }

    fun requireUnchanged() {
        require(Files.isRegularFile(path) && Hashes.sha256(path) == sha256) { "validated runtime receipt changed: $path" }
    }

    fun document() = mapOf("path" to path.toString(), "sha256" to sha256)
}

/** Immutable, candidate-bound claims. A packaged artifact is not a runtime pass. */
internal object ReleaseMarkers {
    private val mapper = jacksonObjectMapper()
    private val allTiers = listOf("smoke", "overworld-tele-soak", "tele-soak", "visual")

    fun packageReady(pair: CandidatePair, runId: String, provenance: Path, inventory: Path, selected: ReleaseTierSelection,
                     proofDigest: (Path) -> String = Hashes::sha256) {
        requireStableCandidates(pair)
        val proofs = listOf(provenance, inventory).map { it.toAbsolutePath().normalize() }.associate { path ->
            path.fileName.toString() to mapOf("path" to path.toString(), "sha256" to proofDigest(path))
        }
        require(proofs.keys == setOf("provenance.json", "archive-members.json")) { "package proof paths do not identify both required files" }
        create(pair.release.resolve("package-ready.json"), mapOf(
            "schema" to "bc.package_ready.v1", "run_id" to runId, "status" to "packaged",
            "created_at" to Instant.now().toString(), "candidates" to pair.document(),
            "proofs_sha256" to proofs.mapValues { (_, proof) -> proof.getValue("sha256") },
            "proofs" to proofs,
            "selected_runtime_tiers" to selected.tiers,
            "tiers" to allTiers.associateWith { if (it in selected.tiers) "pending" else "not_run" }))
    }

    fun ready(pair: CandidatePair, runId: String, selected: ReleaseTierSelection, receipts: Map<String, ValidatedRuntimeReceipt>) {
        require("smoke" in selected.tiers && receipts.keys == selected.tiers.toSet()) { "Smoke and every requested tier must pass before ready" }
        val validated = receipts.mapValues { (_, receipt) -> receipt.document() }
        requireStableCandidates(pair)
        val packagePath = pair.release.resolve("package-ready.json")
        val packageBytes = Files.newInputStream(packagePath, java.nio.file.LinkOption.NOFOLLOW_LINKS).use { it.readAllBytes() }
        val packageHash = Hashes.sha256(packageBytes)
        val packageClaim = mapper.readTree(packageBytes)
        require(packageClaim.path("schema").asText() == "bc.package_ready.v1" &&
            packageClaim.path("run_id").asText() == runId &&
            packageClaim.path("candidates") == mapper.valueToTree<com.fasterxml.jackson.databind.JsonNode>(pair.document()) &&
            packageClaim.path("selected_runtime_tiers").map { it.asText() } == selected.tiers &&
            listOf("provenance.json", "archive-members.json").all { name ->
                val proof = packageClaim.path("proofs").path(name)
                val path = Path.of(proof.path("path").asText())
                path.fileName.toString() == name && proof.path("sha256").asText() == Hashes.sha256(path) &&
                    packageClaim.path("proofs_sha256").path(name).asText() == proof.path("sha256").asText()
            }) {
            "package marker, proof or selected runtime tiers do not match Smoke acceptance"
        }
        receipts.values.forEach(ValidatedRuntimeReceipt::requireUnchanged)
        require(Files.isRegularFile(packagePath, java.nio.file.LinkOption.NOFOLLOW_LINKS) && Hashes.sha256(packagePath) == packageHash) {
            "package marker changed during ready verification"
        }
        create(pair.release.resolve("ready.json"), mapOf(
            "schema" to "bc.release_ready.v4", "run_id" to runId, "status" to "passed",
            "created_at" to Instant.now().toString(), "candidates" to pair.document(),
            "package_ready_sha256" to packageHash,
            "tiers" to allTiers.associateWith { tier ->
                mapOf("status" to if (tier in validated) "passed" else "not_run", "receipt" to validated[tier])
            }))
    }

    fun result(evidence: Path, runId: String, selected: ReleaseTierSelection, passed: Map<String, ValidatedRuntimeReceipt>, failure: String?,
               failures: Map<String, String> = emptyMap()) {
        require(failures.keys.all { it in selected.tiers && it !in passed })
        val broken = failures.toMutableMap()
        val retained = passed.filter { (tier, receipt) ->
            try { receipt.requireUnchanged(); true } catch (error: Exception) {
                if (failure == null) throw error
                broken[tier] = error.message ?: error.toString()
                false
            }
        }
        require(failure != null || (broken.isEmpty() && retained.keys == selected.tiers.toSet()))
        create(evidence.resolve("release-result.json"), mapOf(
            "schema" to "bc.release_result.v2", "run_id" to runId,
            "status" to if (failure != null) "failed" else if ("smoke" in passed) "passed" else "packaged",
            "failure" to failure, "selected_runtime_tiers" to selected.tiers,
            "tiers" to allTiers.associateWith { tier ->
                mapOf("status" to when (tier) { in broken -> "failed"; in retained -> "passed"; else -> "not_run" },
                    "failure" to broken[tier], "receipt" to retained[tier]?.document())
            }))
    }

    private fun create(path: Path, value: Any) {
        publishImmutableFile(path, mapper.writerWithDefaultPrettyPrinter().writeValueAsBytes(value))
    }
}
