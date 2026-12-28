package com.goodcontent.tests

internal const val TELE_SOAK_MIN_SPACING_BLOCKS = 10_000.0
internal const val TELE_SOAK_TARGET_SPACING_BLOCKS = TELE_SOAK_MIN_SPACING_BLOCKS + 1.0

/** Allocates fresh horizontal targets across the whole connected Tele Soak itinerary.
 * A Font entry is observed, not commanded: the next ordinary remote target must
 * advance beyond both that actual landing and every earlier dimension target. */
internal class RemoteLandingCursor {
    private var furthestX = 0.5

    // One block of command-target tolerance is not a distance waiver.
    fun nextX(): Double = furthestX + TELE_SOAK_TARGET_SPACING_BLOCKS

    fun observe(actualX: Double) {
        require(actualX.isFinite()) { "invalid observed remote landing X: $actualX" }
        furthestX = maxOf(furthestX, actualX)
    }

    fun furthestX(): Double = furthestX
}
