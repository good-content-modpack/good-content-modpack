package com.goodcontent.tests

import com.fasterxml.jackson.module.kotlin.jacksonObjectMapper
import java.nio.file.Files
import java.nio.file.LinkOption.NOFOLLOW_LINKS
import java.nio.file.Path

/** A failed run is a checkpoint for investigation, never a source of accepted test evidence. */
internal data class DiagnosticReplay(
    val sourceRunId: String,
    val sourceEvidence: Path,
    val sourceCandidates: Map<String, String>,
    val roster: List<String>?,
    val failedHop: HopCursor?,
    val singleHop: Boolean = false,
) {
    // A diagnostic suffix runs only its remaining slots, never an acceptance sweep.
    fun remainingSeconds(request: SessionRequest): Long =
        if (request.tier == SessionTier.TELE_SOAK) 0 else request.connectedDuration.seconds
}

internal data class HopCursor(val dimension: String, val circuit: Int)

internal fun loadDiagnosticReplay(root: Path, tier: SessionTier, source: Path): DiagnosticReplay {
    val path = source.toRealPath()
    val evidenceRoot = root.resolve("generated/test-evidence").toRealPath()
    require(path.startsWith(evidenceRoot) && evidenceRoot.relativize(path).nameCount == 3 && path.fileName.toString() == "run.json" &&
        path.parent.fileName.toString() in setOf(tier.selector, "${tier.selector}-diagnostic")) {
        "diagnostic source must be retained $tier evidence under generated/test-evidence"
    }
    val mapper = jacksonObjectMapper()
    val receipt = mapper.readTree(path.toFile())
    val diagnostic = path.parent.fileName.toString() == "${tier.selector}-diagnostic"
    val runId = receipt.path("run_id").textValue()
    require(receipt.path("schema").asText() == "bc.session_run.v2" &&
        receipt.path("status").asText() == "failed" && receipt.path("tier").asText() == tier.selector &&
        runId == path.parent.parent.fileName.toString() && receipt.path("diagnostic").let { it.isBoolean && it.booleanValue() == diagnostic } &&
        receipt.path("acceptance_eligible").let { it.isBoolean && it.booleanValue() != diagnostic }) {
        "only a correlated failed $tier run may be investigated; passed or running evidence cannot be replayed"
    }
    val eventsPath = path.parent.resolve("events.jsonl")
    require(Files.isRegularFile(eventsPath, NOFOLLOW_LINKS)) { "diagnostic source lacks regular unlinked raw events" }
    val bytes = Files.newInputStream(eventsPath, NOFOLLOW_LINKS).use { it.readAllBytes() }
    val digest = Regex("[a-f0-9]{64}")
    // Only a non-diagnostic Tele Soak currently promises a terminal raw-event hash.
    if (receipt.has("events_sha256") || (tier.isTeleSoak && !diagnostic)) {
        val expected = receipt.path("events_sha256").textValue()
        require(expected != null && digest.matches(expected) && Hashes.sha256(bytes) == expected) {
            "diagnostic source events digest is missing, invalid or changed after failure"
        }
    }
    val events = bytes.inputStream().bufferedReader().useLines { lines -> lines.map(mapper::readTree).toList() }
    fun ofType(type: String) = events.filter { it.path("type").asText() == type }
    val start = ofType("session_started").singleOrNull()
    val finish = ofType("session_finished").singleOrNull()
    val candidates = receipt.path("candidates")
    require(start != null && start === events.first() && start.path("tier").asText() == tier.selector &&
        candidates.isObject && start.path("candidates") == candidates &&
        listOf("client", "server").all { name -> !candidates.path(name).textValue().isNullOrBlank() } &&
        listOf("client_sha256", "server_sha256").all { name -> candidates.path(name).textValue()?.let(digest::matches) == true }) {
        "failed run lacks matching start and candidate identity"
    }
    require(finish != null && finish === events.last() && listOf("success", "diagnostic_complete").all { field ->
        finish.path(field).let { it.isBoolean && !it.booleanValue() }
    } && !finish.path("failure").textValue().isNullOrBlank()) {
        "diagnostic source lacks a unique terminal failure event"
    }
    val rosterEvents = ofType("dimension_roster")
    require(rosterEvents.size <= 1) { "diagnostic source has competing rosters" }
    val roster = rosterEvents.singleOrNull()?.path("dimensions")?.takeIf { it.isArray }?.map { it.asText() }
    val hop = ofType("hop_started").lastOrNull()?.let { row ->
        val circuit = row.path("circuit")
        require(circuit.isIntegralNumber && circuit.canConvertToInt() && circuit.intValue() == 0) {
            "nonzero or invalid Tele Soak circuit checkpoints are not replayable"
        }
        HopCursor(row.path("dimension").asText(), circuit.intValue())
    }
    if (tier.isTeleSoak) require(hop == null || (roster != null && hop.dimension in roster)) {
        "failed Tele Soak checkpoint has no valid dimension"
    }
    // A diagnostic suffix cannot borrow time from the failed run. Historical
    // timestamps need not be interpretable to validate the retained hop cursor.
    return DiagnosticReplay(runId, path, mapOf(
        "client_sha256" to candidates.path("client_sha256").asText(),
        "server_sha256" to candidates.path("server_sha256").asText()), roster, hop)
}
