package com.goodcontent.tests.release

import java.util.concurrent.CancellationException

/** Each runner owns a distinct fixture. Never continue after cancellation or artifact drift. */
internal fun runIndependentTiers(selection: ReleaseTierSelection, passed: MutableMap<String, ValidatedRuntimeReceipt>,
                                 failed: MutableMap<String, String>, verifyArtifacts: () -> Unit,
                                 run: (String) -> ValidatedRuntimeReceipt) {
    require(passed.isEmpty() && failed.isEmpty())
    verifyArtifacts()
    for (tier in selection.tiers) {
        if (Thread.currentThread().isInterrupted) throw InterruptedException()
        try {
            passed[tier] = run(tier)
        } catch (error: Exception) {
            if (error is InterruptedException || error is CancellationException || Thread.currentThread().isInterrupted) throw error
            failed[tier] = error.message ?: error.toString()
        }
        verifyArtifacts()
    }
    check(failed.isEmpty()) { failed.entries.joinToString("\n") { "${it.key}: ${it.value}" } }
}

/** Release-time tier selection is separate from the acceptance rules inside each runner. */
internal data class ReleaseTierSelection(val tiers: List<String>) {
    companion object {
        private val order = listOf("smoke", "overworld-tele-soak", "tele-soak")

        fun parse(value: String, obsoleteMinutes: Int): ReleaseTierSelection {
            require(value.isNotBlank()) { "runtime tier selection must be explicit (use none for package-only)" }
            val selected = if (value == "none") emptyList() else value.split(',')
            require(selected.distinct().size == selected.size && selected.all { it in order } && selected == order.filter { it in selected }) {
                "runtime tiers must be none or an ordered, non-repeated subset of smoke,overworld-tele-soak,tele-soak"
            }
            require(obsoleteMinutes == 0) { "ordinary Soak and --soak-minutes are no longer supported" }
            return ReleaseTierSelection(selected)
        }
    }

    fun status(receipts: Map<String, Any?> = emptyMap()): Map<String, String> =
        listOf("smoke", "overworld-tele-soak", "tele-soak", "visual").associateWith { tier ->
            if (tier in receipts) "passed" else "not_run"
        }
}
